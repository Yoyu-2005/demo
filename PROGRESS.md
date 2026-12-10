# Progress

## Phase 0 - scaffold
- Backend (config, JSON logs, request id, error envelope, health, Alembic) and Vite/React/Tailwind/shadcn frontend scaffolded.
- make install / dev / lint / test pass (4 backend, 5 frontend tests) via mingw32-make on Windows.
- Phase plan taken from BUILD_PROMPTS.md (no PHASES.md found).

## Phase 1 - backend core
- Models and migration 0001, JWT auth, pure rules engine (2026.1), state machine, policy/estimate/claim APIs, minimal seed.
- 79 backend tests, 96% coverage on services/; golden Rs 68,500, zero-dep Rs 83,000, theft Rs 5,98,000 exact.
- Submit runs the rules synchronously and stops at SUBMITTED until Phase 2.
