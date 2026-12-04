# Database access

SQL access from Go with `database/sql`: pool setup, queries, scanning and NULLs, transactions and retries, batching, migrations and tests. Read it when writing, reviewing or debugging code that talks to PostgreSQL, MySQL/MariaDB or SQLite.

## Contents

- [Library choice](#library-choice)
- [Open and configure the pool](#open-and-configure-the-pool)
- [Queries](#queries)
- [Scanning and NULL](#scanning-and-null)
- [Errors](#errors)
- [Transactions](#transactions)
- [Prepared statements](#prepared-statements)
- [Performance: N+1, batches, pagination](#performance-n1-batches-pagination)
- [Schema, indexes and migrations](#schema-indexes-and-migrations)
- [Testing](#testing)
- [Review checklist](#review-checklist)

## Library choice

Default: `database/sql` plus a driver. Move up only when the simpler layer cannot do the job, or the project already uses the library.

| Layer                        | Use when                                                                                                                                                                               | Cost                                                                           |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `database/sql` + driver      | Default. Portable, no extra dependency                                                                                                                                                 | Manual `Scan`                                                                  |
| `sqlx`                       | The project already uses it, or manual scanning of many wide rows has become the real maintenance burden. Adds `GetContext`/`SelectContext`, `db:"col"` tags, `sqlx.In`, named queries | One dependency; same pool and semantics as `database/sql`                      |
| `pgx` native API (`pgxpool`) | PostgreSQL only, and you need COPY, LISTEN/NOTIFY, native arrays or `pgx.CollectRows`/`pgx.RowToStructByName`                                                                          | Not portable; API differs from `database/sql`                                  |
| ORM (GORM, ent)              | Only when the project already uses one                                                                                                                                                 | Hidden query generation (invisible N+1), hooks, migrations coupled to app code |

- `pgx` also ships a `database/sql` driver (`github.com/jackc/pgx/v5/stdlib`, driver name `pgx`). That is the default PostgreSQL setup: stdlib API, pgx wire protocol.
- Do not introduce an ORM. In an ORM codebase, follow the existing code and still apply the pool, context, transaction and N+1 rules below.
- The rest of this file uses the `database/sql` API. In sqlx the same rules apply with `BeginTxx`, `GetContext`, `SelectContext`.

## Open and configure the pool

- `*sql.DB` is a concurrency-safe pool, not a connection. Create one per database at startup, pass it down, close it at shutdown. Never open per request.
- `sql.Open` does not connect. Call `db.PingContext(ctx)` with a timeout at startup and fail fast.
- The defaults are unsafe for a service: unlimited open connections, 2 idle, no lifetime. Always set all four.

```go
db, err := sql.Open("pgx", dsn)
if err != nil {
	return nil, fmt.Errorf("open database: %v", err)
}
db.SetMaxOpenConns(25)                 // hard cap; requests queue above it
db.SetMaxIdleConns(10)                 // warm connections; capped at MaxOpenConns
db.SetConnMaxLifetime(5 * time.Minute) // recycle after failover, DNS change
db.SetConnMaxIdleTime(time.Minute)     // shrink the pool when traffic drops
```

| Setting           | Too low                         | Too high                            |
| ----------------- | ------------------------------- | ----------------------------------- |
| `MaxOpenConns`    | Requests queue for a connection | Server overwhelmed                  |
| `MaxIdleConns`    | Reconnect on every burst        | Idle connections hold server memory |
| `ConnMaxLifetime` | Constant reconnect overhead     | Stale connections after failover    |
| `ConnMaxIdleTime` | Same as low `MaxIdleConns`      | Idle connections linger             |

- Sizing: `MaxOpenConns` times the number of app instances must stay under the server's connection limit, with headroom for migrations and admin sessions.
- Watch `db.Stats()`: a steadily climbing `WaitCount`/`WaitDuration` means the pool is exhausted. Raise `MaxOpenConns` or fix slow queries and leaked rows. `OpenConnections` pinned at the cap says the same.
- Export stats at scrape time rather than from a polling goroutine. With Prometheus already in the project, `collectors.NewDBStatsCollector(db, "primary")` does this.

## Queries

- Every call takes a context: `QueryContext`, `QueryRowContext`, `ExecContext`, `BeginTx`, `PrepareContext`, `PingContext`. The non-context variants ignore cancellation, so a query keeps running after the client has gone.
- Always use placeholders (`$1` PostgreSQL, `?` MySQL/SQLite). Never build SQL from input with `fmt.Sprintf` or concatenation.
- `ExecContext` for statements that return no rows. `QueryContext` for them returns a `*sql.Rows` that holds a connection until closed.
- `defer rows.Close()` immediately after the error check, and check `rows.Err()` after the loop. A leaked `Rows` leaks a pool connection.
- List columns explicitly. `SELECT *` breaks positional `Scan` when the schema changes and fetches data nobody reads.
- Identifiers (column names, sort direction) cannot be placeholders. Map input through an allowlist and interpolate only the allowlisted constant.

```go
var sortColumns = map[string]string{"name": "name", "created": "created_at"}

col, ok := sortColumns[sortParam]
if !ok {
	return nil, fmt.Errorf("%w: %q", ErrInvalidSort, sortParam)
}
query := "SELECT id, name FROM users ORDER BY " + col
```

Dynamic `IN` lists:

| Database      | Pattern                                                                                                     |
| ------------- | ----------------------------------------------------------------------------------------------------------- |
| PostgreSQL    | `WHERE id = ANY($1)` with a slice argument (pgx accepts `[]int64` directly; `lib/pq` needs `pq.Array(ids)`) |
| MySQL, SQLite | Generate one `?` per element and pass the elements as args                                                  |
| sqlx projects | `sqlx.In(query, ids)` then `db.Rebind(query)`                                                               |

```go
placeholders := strings.TrimSuffix(strings.Repeat("?,", len(ids)), ",")
query := "SELECT id, name FROM users WHERE id IN (" + placeholders + ")"
args := make([]any, len(ids))
for i, id := range ids {
	args[i] = id
}
rows, err := db.QueryContext(ctx, query, args...)
```

An empty list produces invalid SQL (`IN ()`); return early when `len(ids) == 0`.

## Scanning and NULL

```go
rows, err := db.QueryContext(ctx, `SELECT id, name, bio FROM users WHERE active = $1`, true)
if err != nil {
	return nil, fmt.Errorf("query users: %v", err)
}
defer rows.Close()

var users []User
for rows.Next() {
	var u User
	if err := rows.Scan(&u.ID, &u.Name, &u.Bio); err != nil {
		return nil, fmt.Errorf("scan user: %v", err)
	}
	users = append(users, u)
}
if err := rows.Err(); err != nil { // Next returning false is not proof of success
	return nil, fmt.Errorf("iterate users: %v", err)
}
return users, nil
```

Scanning NULL into a non-pointer `string`, `int64` or `time.Time` is a runtime error. Pick one approach per nullable column:

| Approach                                                 | Use when                                                  | Note                                                                   |
| -------------------------------------------------------- | --------------------------------------------------------- | ---------------------------------------------------------------------- |
| Pointer field (`*string`, `*time.Time`)                  | Default                                                   | `nil` is NULL; marshals to JSON `null`, or is dropped with `omitempty` |
| `sql.Null[T]` (Go 1.22+) or `sql.NullString` and friends | You want a value type and no pointer                      | Check `.Valid`; needs custom JSON marshaling                           |
| `COALESCE(col, '')` in the query                         | NULL and the zero value mean the same thing to the caller | Loses the distinction on purpose                                       |

- Keep `db` and `json` tags on separate concerns: a storage struct that doubles as an API response couples the schema to the wire format. Share one struct only when both really are the same shape.
- A single-row `QueryRowContext(...).Scan(...)` reports "no row" as `sql.ErrNoRows` from `Scan`.

## Errors

- Translate `sql.ErrNoRows` into a domain sentinel at the data-access boundary. Never return `nil, nil` for "not found".
- Annotate other failures with `%v`. Wrapping a driver error with `%w` makes the driver part of your API; do it only where a caller must inspect it (the transaction retry loop below is the usual case).
- Context errors (`context.Canceled`, `context.DeadlineExceeded`) mean stop: return, do not retry or log as a database fault.

```go
func (s *Store) User(ctx context.Context, id int64) (*User, error) {
	var u User
	err := s.db.QueryRowContext(ctx, `SELECT id, name FROM users WHERE id = $1`, id).Scan(&u.ID, &u.Name)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, ErrUserNotFound
	}
	if err != nil {
		return nil, fmt.Errorf("query user %d: %v", id, err)
	}
	return &u, nil
}
```

| Condition                       | Detect                                                    | Action                                              |
| ------------------------------- | --------------------------------------------------------- | --------------------------------------------------- |
| Row not found                   | `errors.Is(err, sql.ErrNoRows)`                           | Return the domain sentinel                          |
| Unique violation                | Driver error code: PostgreSQL `23505`, MySQL `1062`       | Return a conflict sentinel                          |
| Serialization failure, deadlock | PostgreSQL `40001`, `40P01`; MySQL `1213`                 | Retry the whole transaction                         |
| Database unreachable            | `PingContext` or any call fails at connect                | Fail fast at startup; retry with backoff at runtime |
| Context canceled or timed out   | `errors.Is(err, context.Canceled)` and `DeadlineExceeded` | Stop and propagate                                  |

Driver error types: `*pgconn.PgError` (`.Code`, pgx), `*pq.Error` (`.Code`, lib/pq), `*mysql.MySQLError` (`.Number`). Match with `errors.As`, and keep the driver import inside the data-access package.

## Transactions

Use a transaction whenever two or more statements must succeed or fail together.

```go
func inTx(ctx context.Context, db *sql.DB, opts *sql.TxOptions, fn func(tx *sql.Tx) error) error {
	tx, err := db.BeginTx(ctx, opts)
	if err != nil {
		return fmt.Errorf("begin transaction: %w", err)
	}
	defer tx.Rollback() //nolint:errcheck // returns sql.ErrTxDone after Commit; the first error is the one to report

	if err := fn(tx); err != nil {
		return err
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("commit transaction: %w", err)
	}
	return nil
}
```

- The deferred `Rollback` covers every early return and panic. It is a no-op after a successful `Commit`.
- Inside the transaction call methods on `tx`, never on `db`. A `db` call runs on another connection, outside the transaction, and deadlocks when the pool is exhausted.
- A transaction owns one connection. Finish or close a `*sql.Rows` before issuing the next statement on the same `tx`; drivers reject the overlap as a busy connection.
- Canceling the context passed to `BeginTx` rolls the transaction back. `Commit` then returns an error; treat it as not committed.
- Keep transactions short. No HTTP calls, no user think time, no unbounded loops while holding locks.
- `%w` is deliberate in the helper: the retry loop needs the driver error code.

Isolation levels (`&sql.TxOptions{Isolation: ...}`; `nil` options means the server default, which is READ COMMITTED on PostgreSQL and REPEATABLE READ on MySQL InnoDB):

| Level                     | Use when                                                             |
| ------------------------- | -------------------------------------------------------------------- |
| `sql.LevelReadCommitted`  | Most operations                                                      |
| `sql.LevelRepeatableRead` | Several reads in the transaction must see one consistent snapshot    |
| `sql.LevelSerializable`   | Money, inventory, any invariant spanning rows. Requires a retry loop |

Read-modify-write needs a lock or serializable isolation. Without one, two transactions read the same value and one update is lost.

```go
var balance int64
err := tx.QueryRowContext(ctx, `SELECT balance FROM accounts WHERE id = $1 FOR UPDATE`, id).Scan(&balance)
// the row stays locked until Commit or Rollback
```

| Clause              | Effect                                                     |
| ------------------- | ---------------------------------------------------------- |
| `FOR UPDATE`        | Locks the rows for writing; other writers and lockers wait |
| `FOR UPDATE NOWAIT` | Same, but fails at once instead of waiting                 |
| `FOR SHARE`         | Blocks writers, allows other readers                       |

Lock rows in a consistent order (for example ascending primary key) across code paths to avoid deadlocks.

Retry serialization failures and deadlocks by rerunning the whole transaction, never a single statement:

```go
func retryTx(ctx context.Context, db *sql.DB, opts *sql.TxOptions, fn func(tx *sql.Tx) error) error {
	const maxAttempts = 3
	backoff := 20 * time.Millisecond

	var err error
	for range maxAttempts {
		err = inTx(ctx, db, opts, fn)
		if !isRetryable(err) {
			return err
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(backoff):
			backoff *= 2
		}
	}
	return fmt.Errorf("transaction failed after %d attempts: %v", maxAttempts, err)
}

func isRetryable(err error) bool {
	var pgErr *pgconn.PgError // github.com/jackc/pgx/v5/pgconn
	return errors.As(err, &pgErr) && (pgErr.Code == "40001" || pgErr.Code == "40P01")
}
```

`fn` runs more than once, so it must have no side effects outside the database (no emails, no queue publishes, no mutation of captured variables that a retry would double-apply).

## Prepared statements

- `db.QueryContext` with arguments already sends parameters separately from the SQL text. An explicit `Prepare` is a performance tool, not a safety requirement.
- Prepare only a statement that runs many times in a hot path or loop: `stmt, err := db.PrepareContext(ctx, query)`, then `defer stmt.Close()`. A `*sql.Stmt` from `db` is safe for concurrent use and is re-prepared transparently on each pool connection it lands on.
- Never prepare per request and forget `Close`: each leaked statement holds server-side resources.
- Inside a transaction use `tx.PrepareContext`, or `tx.StmtContext(ctx, stmt)` to bind an existing statement to the transaction's connection. A `tx` statement dies with the transaction.
- Connection poolers in transaction mode (PgBouncer) can break server-side prepared statements. Check the pooler configuration before adding them.

## Performance: N+1, batches, pagination

- N+1: a query inside a loop over the rows of another query. Replace it with a `JOIN`, or collect the keys and run one `WHERE id = ANY($1)` / `IN (...)` query, then group the results in a map.
- Writes: neither row by row (one round trip each) nor one giant statement (long locks, memory, timeouts). Batch 100 to 1,000 rows; fewer for wide rows.
- Multi-row `INSERT` with generated placeholders. PostgreSQL and MySQL cap one statement at 65,535 parameters, so `batch size * columns` must stay below that.

```go
func insertUsers(ctx context.Context, db *sql.DB, users []User) error {
	const batchSize = 500
	for batch := range slices.Chunk(users, batchSize) {
		var sb strings.Builder
		sb.WriteString("INSERT INTO users (name, email) VALUES ")
		args := make([]any, 0, len(batch)*2)
		for i, u := range batch {
			if i > 0 {
				sb.WriteByte(',')
			}
			fmt.Fprintf(&sb, "($%d,$%d)", i*2+1, i*2+2)
			args = append(args, u.Name, u.Email)
		}
		if _, err := db.ExecContext(ctx, sb.String(), args...); err != nil {
			return fmt.Errorf("insert %d users: %v", len(batch), err)
		}
	}
	return nil
}
```

- Wrap the batches in one transaction only when the load must be all-or-nothing; otherwise each batch commits on its own and a failure is resumable.
- Bulk load on PostgreSQL with native pgx: `pool.CopyFrom(ctx, pgx.Identifier{"users"}, []string{"name", "email"}, pgx.CopyFromRows(rows))` uses the COPY protocol and beats multi-row `INSERT` for large loads. sqlx projects: `NamedExecContext` with a slice of structs.
- Pagination: keyset, not `OFFSET`. `OFFSET n` scans and discards `n` rows, so deep pages get slower. Use `WHERE created_at > $1 ORDER BY created_at LIMIT $2` on an indexed, unique (or tie-broken) column. `LIMIT` always comes with `ORDER BY`.
- Existence checks: `SELECT EXISTS (SELECT 1 FROM ... WHERE ...)`, not `COUNT(*)`.
- Measure before changing a query: `EXPLAIN ANALYZE` on realistic data.

## Schema, indexes and migrations

- Schema and index changes go through a migration tool, versioned in source control, reviewed by a person and applied by the deploy pipeline. Never run ad hoc DDL against a shared database from application code or a debugging session.
- Propose schema or index changes with evidence (query plan, scan counts, table size) and let the owner decide. Correct design depends on data volume and access patterns that are not visible in the code.
- Tools: golang-migrate (CLI and Go library), Atlas (declarative), Flyway (JVM). Use whichever the project already has; golang-migrate is the default for a new Go project.

```bash
DATABASE_URL='postgres://localhost:5432/app?sslmode=disable'
migrate create -ext sql -dir migrations -seq add_users_email_index
migrate -path migrations -database "${DATABASE_URL}" up
migrate -path migrations -database "${DATABASE_URL}" down 1
```

- Each migration is a `NNNNNN_name.up.sql` / `.down.sql` pair. Never edit a migration that has been applied anywhere; add a new one.
- Keep behavior visible in Go and SQL files. Do not add triggers, stored procedures or row-level security as a hidden part of application logic; if the database already has them, document the dependency next to the query.

Index hints worth raising in review:

- Add: foreign-key columns (PostgreSQL does not index them automatically), columns in frequent `WHERE`/`JOIN`/`ORDER BY`, composite indexes matching multi-column filters, partial indexes for a constant filter (`WHERE active`).
- Remove: duplicates, indexes that are never scanned, wide composites where a narrower one serves.

```sql
SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'users';
SELECT relname, indexrelname, idx_scan FROM pg_stat_user_indexes ORDER BY idx_scan LIMIT 20;
```

## Testing

| What                                          | Fake at the consumer | Real database |
| --------------------------------------------- | -------------------- | ------------- |
| Business logic                                | yes                  |               |
| SQL correctness, NULL round-trips             |                      | yes           |
| Constraint violations and their error mapping |                      | yes           |
| Transaction boundaries, locking, retries      |                      | yes           |
| Not-found and other error paths               | yes                  | yes           |

- SQL is only tested by running it on the real engine. Do not substitute SQLite for PostgreSQL, and never point tests at production.
- Business logic depends on a small interface declared where it is used (one to three methods), satisfied by the concrete store. Test it with a hand-written fake. Do not create a repository interface per table up front.
- `go-sqlmock` asserts query text, not correctness. Use it only where the project already does, typically to force a driver error that is hard to produce for real.
- Gate real-database tests so `go test ./...` stays hermetic: a `//go:build integration` tag, run with `go test -tags=integration ./...`.
- Isolation: one database per package run, one transaction per test, rolled back in cleanup. Write data-access functions against the method set shared by `*sql.DB` and `*sql.Tx` so tests can pass the transaction.

```go
// dbtx is satisfied by *sql.DB and *sql.Tx.
type dbtx interface {
	ExecContext(ctx context.Context, query string, args ...any) (sql.Result, error)
	QueryContext(ctx context.Context, query string, args ...any) (*sql.Rows, error)
	QueryRowContext(ctx context.Context, query string, args ...any) *sql.Row
}
```

```go
func testTx(t *testing.T, db *sql.DB) *sql.Tx {
	t.Helper()
	tx, err := db.BeginTx(t.Context(), nil)
	if err != nil {
		t.Fatalf("begin: %v", err)
	}
	t.Cleanup(func() {
		if err := tx.Rollback(); err != nil && !errors.Is(err, sql.ErrTxDone) {
			t.Errorf("rollback: %v", err)
		}
	})
	return tx
}
```

- Code that manages its own transactions (the retry helper, `FOR UPDATE` contention) cannot run inside the per-test transaction. Give those tests their own rows and clean up explicitly.
- Database source: `TEST_DATABASE_URL` when CI provides a service container, otherwise `testcontainers-go` started once in `TestMain`. Apply the real migrations to it rather than a hand-kept test schema.

```go
ctr, err := postgres.Run(ctx, "postgres:16-alpine",
	postgres.WithDatabase("testdb"),
	postgres.WithUsername("test"),
	postgres.WithPassword("test"),
	testcontainers.WithWaitStrategy(
		wait.ForLog("database system is ready to accept connections").
			WithOccurrence(2).
			WithStartupTimeout(30*time.Second),
	),
)
if err != nil {
	return fmt.Errorf("start postgres: %v", err)
}
dsn, err := ctr.ConnectionString(ctx, "sslmode=disable")
```

`postgres` here is `github.com/testcontainers/testcontainers-go/modules/postgres`. Terminate the container when `m.Run()` returns.

## Review checklist

- [ ] Every call uses a `*Context` method with the request context.
- [ ] No SQL built from input; identifiers come from an allowlist.
- [ ] `rows.Close()` deferred and `rows.Err()` checked; no `QueryContext` for statements without rows.
- [ ] `sql.ErrNoRows` mapped to a domain sentinel; no `nil, nil`.
- [ ] Multi-statement writes are in a transaction with a deferred `Rollback`; only `tx` is used inside.
- [ ] Read-modify-write is protected by `FOR UPDATE` or serializable isolation with a whole-transaction retry.
- [ ] Pool limits are set and sized against the server limit.
- [ ] No query inside a loop over query results; bulk writes are batched.
- [ ] Nullable columns scan into pointers or `sql.Null[T]`.
- [ ] Schema changes arrive as reviewed migration files.

## Related

`references/context.md`, `references/errors.md`, `references/security.md`, `references/testing.md`, `references/observability.md`, `references/graphql.md`

## Sources

- <https://go.dev/doc/database/>
- <https://pkg.go.dev/database/sql>
- <https://github.com/jackc/pgx>
- <https://github.com/golang-migrate/migrate>
