# Examples

Each pair shows code that fails one of the three tests, the line of the test
it fails, and the smallest rewrite that passes. The rewrites are not the only
correct answer. They show the shape of the move.

## 1. Single responsibility

### Before (Python)

```python
class ReportService:
    def __init__(self, db, smtp, template_dir):
        self.db = db
        self.smtp = smtp
        self.template_dir = template_dir

    def monthly_sales(self, month):
        rows = self.db.query("SELECT ... WHERE month = ?", month)
        return [SalesLine(*r) for r in rows]

    def render_html(self, lines):
        tpl = open(f"{self.template_dir}/sales.html").read()
        return tpl.replace("{{rows}}", "".join(f"<tr>{l}</tr>" for l in lines))

    def email_to_finance(self, html):
        self.smtp.send("finance@example.com", "Monthly sales", html)
```

**Who asks for a change?** The finance analyst asks when the query changes.
The designer asks when the HTML changes. The ops team asks when mail routing
changes. Three askers, one class. The constructor already tells you: three
unrelated dependencies.

### After

```python
class SalesQuery:
    def __init__(self, db): self.db = db
    def monthly(self, month) -> list[SalesLine]:
        rows = self.db.query("SELECT ... WHERE month = ?", month)
        return [SalesLine(*r) for r in rows]

class SalesReportRenderer:
    def __init__(self, template_dir): self.template_dir = template_dir
    def html(self, lines: list[SalesLine]) -> str:
        tpl = open(f"{self.template_dir}/sales.html").read()
        return tpl.replace("{{rows}}", "".join(f"<tr>{l}</tr>" for l in lines))

class FinanceMailer:
    def __init__(self, smtp): self.smtp = smtp
    def send_report(self, subject: str, html: str) -> None:
        self.smtp.send("finance@example.com", subject, html)
```

Each class has one asker and one dependency. The original `ReportService`
can survive as a four-line orchestration function if a caller needs the
whole flow in one call. Do not keep it as a class.

### Before (TypeScript)

```ts
export function handleSignup(req: Request): Response {
  const body = JSON.parse(req.body);
  if (!/^[^@]+@[^@]+$/.test(body.email)) return json(400, { error: "bad email" });
  if (body.password.length < 12) return json(400, { error: "short password" });
  const hash = bcrypt.hashSync(body.password, 12);
  db.prepare("INSERT INTO users (email, hash) VALUES (?, ?)").run(body.email, hash);
  mailer.send(body.email, "Welcome", welcomeTemplate(body.email));
  return json(201, { ok: true });
}
```

Askers: the security team (password policy and hashing), the DBA (schema),
the marketing team (welcome mail), the API owner (status codes and shapes).

### After

```ts
export function handleSignup(req: Request): Response {
  const parsed = parseSignupRequest(req);
  if (!parsed.ok) return json(400, { error: parsed.error });
  const user = registerUser(parsed.value);
  return json(201, { ok: true, id: user.id });
}

// application layer
export function registerUser(cmd: SignupCommand): User {
  const credential = Credential.fromPassword(cmd.password); // policy + hashing live here
  const user = users.insert({ email: cmd.email, credential });
  onboarding.welcome(user);
  return user;
}
```

The handler now has one asker: the API owner. `Credential`, `users`, and
`onboarding` each have their own.

## 2. Separation of concerns

### Before (Python)

```python
# orders/api.py
@app.post("/orders/{order_id}/ship")
def ship(order_id: int):
    order = session.execute(select(Order).where(Order.id == order_id)).scalar_one()
    if order.status != "paid" or order.total > 10_000 and not order.manually_approved:
        raise HTTPException(409, "cannot ship")
    order.status = "shipped"
    session.commit()
    return {"status": order.status}
```

**Import test:** this module imports from transport (`app`, `HTTPException`),
infrastructure (`session`, `select`), and holds a business decision (the
shipping eligibility rule). Three families and a decision in a seam.

### After

```python
# orders/domain.py          -- imports nothing from the other families
class Order:
    def can_ship(self) -> bool:
        if self.status != "paid":
            return False
        return self.total <= 10_000 or self.manually_approved

    def ship(self) -> None:
        if not self.can_ship():
            raise CannotShip(self.id)
        self.status = "shipped"

# orders/service.py         -- application: domain + a repository interface
def ship_order(order_id: int, orders: OrderRepository) -> Order:
    order = orders.get(order_id)
    order.ship()
    orders.save(order)
    return order

# orders/api.py             -- transport: a seam with no business decisions
@app.post("/orders/{order_id}/ship")
def ship(order_id: int):
    try:
        order = ship_order(order_id, SqlOrderRepository(session))
    except CannotShip:
        raise HTTPException(409, "cannot ship")
    return {"status": order.status}
```

The `if` in `api.py` is now about routing an exception to a status code.
That is a transport concern, so it stays.

### Before (TypeScript, UI)

```tsx
function PriceTag({ sku }: { sku: string }) {
  const [price, setPrice] = useState<number>();
  useEffect(() => {
    fetch(`/api/prices/${sku}`).then(r => r.json()).then(p => {
      const discounted = p.base * (p.customerTier === "gold" ? 0.9 : 1);
      setPrice(discounted);
    });
  }, [sku]);
  return <span>{price?.toFixed(2)}</span>;
}
```

Presentation component imports transport (`fetch`) and holds a pricing rule.

### After

```tsx
// pricing/rules.ts        -- domain
export function applyTierDiscount(base: number, tier: Tier): number {
  return base * (tier === "gold" ? 0.9 : 1);
}

// pricing/usePrice.ts     -- application hook: orchestrates fetch + rule
export function usePrice(sku: string): number | undefined {
  const quote = useQuote(sku);                  // transport lives in useQuote
  return quote && applyTierDiscount(quote.base, quote.customerTier);
}

// PriceTag.tsx            -- presentation only
function PriceTag({ sku }: { sku: string }) {
  const price = usePrice(sku);
  return <span>{price?.toFixed(2)}</span>;
}
```

## 3. One level of abstraction

### Before (Python)

```python
def export_active_customers(path: str) -> int:
    customers = repo.all()
    active = []
    for c in customers:
        if c.last_order and (date.today() - c.last_order).days < 90:
            active.append(c)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "email", "last_order"])
        for c in active:
            w.writerow([c.id, c.email, c.last_order.isoformat()])
    return len(active)
```

**Read each line.** `repo.all()` is orchestration. The loop with the 90-day
rule is policy wrapped in mechanics. The `with open` block is pure mechanics.
Three rungs in twelve lines.

### After

```python
ACTIVE_WINDOW_DAYS = 90

def export_active_customers(path: str) -> int:
    active = [c for c in repo.all() if is_active(c)]
    write_customer_csv(active, path)
    return len(active)

def is_active(customer: Customer) -> bool:
    if customer.last_order is None:
        return False
    return (date.today() - customer.last_order).days < ACTIVE_WINDOW_DAYS

def write_customer_csv(customers: list[Customer], path: str) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "email", "last_order"])
        for c in customers:
            w.writerow([c.id, c.email, c.last_order.isoformat()])
```

The top function is now three orchestration lines. The policy has a name a
product manager would recognise. The mechanics have a name that says what
they produce. Helpers follow their caller, so the file reads downward.

### Before (TypeScript)

```ts
async function notifyOverdue(accounts: Account[]) {
  for (const a of accounts) {
    if (a.balance > 0 && daysBetween(a.dueDate, new Date()) > 30) {
      const res = await fetch(SMS_URL, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ to: a.phone, text: `Your balance of ${a.balance} is overdue` }),
      });
      if (!res.ok) console.error(`sms failed for ${a.id}: ${res.status}`);
    }
  }
}
```

### After

```ts
async function notifyOverdue(accounts: Account[]) {
  for (const account of accounts.filter(isOverdue)) {
    await sendSms(account.phone, overdueMessage(account));
  }
}

function isOverdue(a: Account): boolean {
  return a.balance > 0 && daysBetween(a.dueDate, new Date()) > OVERDUE_DAYS;
}

function overdueMessage(a: Account): string {
  return `Your balance of ${a.balance} is overdue`;
}

async function sendSms(to: string, text: string): Promise<void> {
  const res = await fetch(SMS_URL, { method: "POST", headers: smsHeaders(), body: JSON.stringify({ to, text }) });
  if (!res.ok) throw new SmsError(to, res.status);
}
```

Note that the rewrite also changed error handling from a log to a thrown
error. That was a hidden policy decision buried in mechanics. Extracting the
mechanics exposed it, which is the usual effect of this test.

## A counter-example: a split that should not happen

```python
def total(items: list[Item]) -> Money:
    return sum((i.price * i.qty for i in items), Money.zero())
```

This is one rung, one asker, one concern. Extracting `line_total(i)` would
add a name without adding meaning. Leave it.
