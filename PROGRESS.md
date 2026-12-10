# Progress

## Phase 0 - scaffold
- Backend (config, JSON logs, request id, error envelope, health, Alembic) and Vite/React/Tailwind/shadcn frontend scaffolded.
- make install / dev / lint / test pass (4 backend, 5 frontend tests) via mingw32-make on Windows.
- Phase plan taken from BUILD_PROMPTS.md (no PHASES.md found).

## Phase 1 - backend core
- Models and migration 0001, JWT auth, pure rules engine (2026.1), state machine, policy/estimate/claim APIs, minimal seed.
- 79 backend tests, 96% coverage on services/; golden Rs 68,500, zero-dep Rs 83,000, theft Rs 5,98,000 exact.
- Submit runs the rules synchronously and stops at SUBMITTED until Phase 2.

## Phase 2 - AI layer and differentiators
- Uploads, Gemini/Mock providers with fallback and guardrail, background pipeline, consistency, risk, counterfactuals, routing, adjuster actions, analytics, 25-claim seed.
- 181 backend + 5 frontend tests, 99% coverage on services/; live Gemini smoke OK with gemini-3.5-flash-lite (2.5-flash is retired for new keys).
- Restored .env.example, which the Phase 1 commit had deleted.
