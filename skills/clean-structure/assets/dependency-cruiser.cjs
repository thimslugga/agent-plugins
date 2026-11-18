/** Layer rules for dependency-cruiser. Copy to .dependency-cruiser.cjs.
 *  Edit the `path` regexes to the project's folder names.
 *  Install: npm i -D dependency-cruiser      Run: npx depcruise src
 *
 *  Families, outermost first:
 *    transport      src/(api|cli|routes|controllers|handlers)
 *    presentation   src/(components|views|ui|templates)
 *    application    src/(services|usecases|hooks)
 *    domain         src/(domain|model|core)
 *    infrastructure src/(infra|infrastructure|db|adapters|clients)
 */
module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      comment: "Cycles mean two modules share a responsibility.",
      from: {},
      to: { circular: true },
    },
    {
      name: "domain-imports-nothing-outer",
      severity: "error",
      comment: "Domain must not depend on any other concern family.",
      from: { path: "^src/(domain|model|core)/" },
      to: {
        path: "^src/(api|cli|routes|controllers|handlers|components|views|ui|templates|services|usecases|hooks|infra|infrastructure|db|adapters|clients)/",
      },
    },
    {
      name: "domain-no-io-libraries",
      severity: "error",
      comment: "Domain must not import transport or persistence libraries.",
      from: { path: "^src/(domain|model|core)/" },
      to: {
        dependencyTypes: ["npm"],
        path: "^(axios|node-fetch|undici|pg|mysql2|mongoose|prisma|@prisma|ioredis|redis|knex|drizzle-orm|express|fastify|koa|react|vue)($|/)",
      },
    },
    {
      name: "presentation-no-infrastructure",
      severity: "error",
      comment: "A component that talks to the database or the network holds transport.",
      from: { path: "^src/(components|views|ui|templates)/" },
      to: { path: "^src/(infra|infrastructure|db|adapters|clients)/" },
    },
    {
      name: "application-no-transport-or-presentation",
      severity: "error",
      comment: "Use cases must not know how they are invoked or rendered.",
      from: { path: "^src/(services|usecases|hooks)/" },
      to: { path: "^src/(api|cli|routes|controllers|handlers|components|views|ui|templates)/" },
    },
    {
      name: "infrastructure-only-adapts-domain",
      severity: "error",
      comment: "Adapters may import domain types to translate them, nothing else.",
      from: { path: "^src/(infra|infrastructure|db|adapters|clients)/" },
      to: { path: "^src/(api|cli|routes|controllers|handlers|components|views|ui|templates|services|usecases|hooks)/" },
    },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: true,
    tsConfig: { fileName: "tsconfig.json" },
    reporterOptions: { text: { highlightFocused: true } },
  },
};
