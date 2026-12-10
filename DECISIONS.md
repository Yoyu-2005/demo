# Decisions

Key engineering decisions for ClaimClear, with the alternatives considered.

| # | Decision | Alternatives | Why |
|---|---|---|---|
| 1 | `BUILD_PROMPTS.md` is used as the phase plan (the requested `PHASES.md` did not exist) and is kept out of the public repo | Wait for `PHASES.md`; commit the prompts | It contains Phases 0–2 verbatim. It is personal build and viva material, not part of the §4 layout |
| 2 | Extra dependencies: `uvicorn` (ASGI server), `psycopg` (Postgres driver), `@hookform/resolvers` (Zod with React Hook Form), `@fontsource-variable/inter` (self-hosted Inter), `clsx`, `tailwind-merge`, `class-variance-authority`, `radix-ui`, `tw-animate-css`, `shadcn`, `react-day-picker`, `date-fns` (required by the shadcn components), `jsdom`, ESLint plugins | Hand-roll equivalents | Each is required to run something already listed in AGENTS.md §3 |
| 3 | TypeScript 5.9 and ESLint 9, not the newest majors | TypeScript 7, ESLint 10, oxlint (the Vite template default) | typescript-eslint and the React ESLint plugins support these versions; AGENTS.md asks for ESLint |
| 4 | `components/ui/form.tsx` written by hand | shadcn CLI | The current shadcn preset no longer ships a `form` component |
| 5 | Single `.env` at the repository root for backend and frontend; `make install` generates `JWT_SECRET` | A default secret in code; two env files | No hard-coded secrets, and one place to configure |
| 6 | Unhandled exceptions are converted to 500 inside the request middleware | `app.exception_handler(Exception)` | Starlette runs that handler outside CORS and the request-id middleware, so the browser could not read the error |
| 7 | Makefile supports Windows (`mingw32-make`) and Unix; `make dev` is a small Python launcher | Shell backgrounding with `&` | `&` does not work under `cmd.exe` |
| 8 | `JWT_SECRET` must be at least 16 characters, with a startup warning below 32 | Hard 32-character minimum | A short local placeholder should not block development; production should use the random value `make install` generates |
| 9 | Money is integer paise (`BigInteger`), rounded half-up per line with integer arithmetic | `float`, `Decimal` | Exact, identical on SQLite and Postgres |
| 10 | The rules engine is a pure function over plain dataclasses; rules live in versioned YAML | Engine reading ORM objects or the database | Dry runs, counterfactuals and exact tests are just function calls |
| 11 | Payable is also capped at the claimed amount | Follow `min(IDV, ...)` only | When a customer declares less than the line total, we must not pay more than was claimed. No effect otherwise |
| 12 | Another customer's resource returns 404, not 403 | 403 | Does not confirm that an id exists (AGENTS.md §13) |
| 13 | Synchronous SQLAlchemy | Async SQLAlchemy | Simpler; FastAPI runs sync endpoints in a thread pool; AI work is off the request path anyway |
| 14 | Enums stored as strings, timestamps as naive UTC through a `UTCDateTime` type, generic `JSON` columns | Native database enums and timestamptz | The same schema and behaviour on SQLite and Postgres |
| 15 | Business dates use India Standard Time | UTC dates | Otherwise an incident "today" looks like the future for the first 5.5 hours of the day |
| 16 | Integer primary keys, human claim numbers `CLM-<year>-<id>` | UUIDs, a separate counter table | No race on numbering; enumeration is blocked by ownership checks |
| 17 | `APPROVE` pays the full claimed amount; `PARTIAL` needs an explicit amount | `APPROVE` accepts the engine amount | `APPROVED` must mean claimed = paid; accepting the engine figure is a `PARTIAL` with that amount |
| 18 | "AI overridden" = a different decision type, or a partial amount other than the engine payable | Compare the decision type only | Changing the money is a real disagreement |
| 19 | The AI recommendation is derived by code from the engine outcome; risk and check results only shape the reason | Ask the LLM | The LLM never decides money or status |
| 20 | Auto-approval also requires payable > 0, successful extraction and no earlier adjuster request | Only the §9 conditions | Stricter, never looser: a person should see anything unusual |
| 21 | A single missing-document counterfactual is shown only when that one upload completes the file | Show one per missing document | §8: keep only single changes that alter the result |
| 22 | The mock provider recognises sample PDFs through a generated manifest keyed by SHA-256; sample dates are relative to the day of generation | Hard-coded hashes and fixed dates | Demo documents stay plausible on any day and across reportlab versions |
| 23 | Seeded claims run through the real rules, checks, routing and adjuster code with backdated timestamps, each with unique PDFs | Insert finished rows | Seed data cannot contradict the engine and never trips the duplicate-document signal |
| 24 | Cached explanations and summaries are written without bumping `claims.version` | Ordinary ORM update | Reading a claim must not make the adjuster's decision look stale |
| 25 | Explanation guardrail also rejects amounts written in words (lakh, thousand, Hindi and Kannada equivalents) | Check only numerals | Words cannot be verified against the data |
| 26 | `GEMINI_MODEL` default stays `gemini-2.5-flash` as specified, although Google now returns 404 for it on new API keys. Smoke-tested with `gemini-3.5-flash-lite` | Change the default silently | AGENTS.md fixes the default; set `GEMINI_MODEL` in `.env` to use Gemini |
| 27 | An adjuster's reason and request message are shown to the customer on the timeline | A separate internal note | The customer needs to know why; the UI must say the text is customer-visible |
