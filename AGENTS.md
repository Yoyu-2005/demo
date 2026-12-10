# ClaimClear — AI-assisted motor insurance claims platform

> This file is the single source of truth for this project. It is already loaded into your context automatically — do not re-read it with a file tool.
> If a request conflicts with this file, follow this file and tell me about the conflict.

---

## 1. Product

**Problem.** Insurance customers struggle to submit claims, track their status, and understand why a claim was approved, reduced or rejected. Administrators drown in manual review.

**Product thesis: "No-surprises claims."**
- **Rules decide.** A deterministic, versioned rules engine computes coverage, payout and hard rejections. Same input + same rules version = same output, always.
- **AI explains and assists.** AI extracts data from documents, explains decisions in plain language, and summarises claims for adjusters. **The LLM never decides money or status.**
- **Humans stay in the loop.** Only low-risk, low-value, fully documented claims are auto-approved. Everything else goes to an adjuster with an AI recommendation.

**Users (2 roles, one backend, one database)**
- `customer` — policyholder. Files and tracks own claims only.
- `adjuster` — reviews all claims, makes decisions, sees analytics.

**Domain scope.** Private car, own-damage claims only. Claim types: `ACCIDENT`, `THEFT`, `NATURAL_CALAMITY`.

**Three differentiators (must ship, must be demo-able):**
1. **Pre-claim coverage estimator** — customer enters rough amounts *before filing*; the rules engine runs in dry-run mode and shows the expected payout.
2. **Counterfactual explanations** — every deduction / rejection / info request shows the smallest change that would alter the outcome (e.g. "With zero-depreciation add-on you'd get +₹14,500").
3. **Cross-document consistency checks** — fields extracted from every document are cross-checked (vehicle number, names, dates, amounts); mismatches feed the risk score and are highlighted side-by-side for the adjuster.

---

## 2. Non-negotiable engineering principles

**Production-ready**
- Layered backend: `api` (routers, thin) → `services` (business logic) → `repositories` (DB access). No business logic in routers.
- Pydantic validation on every input. One error envelope everywhere: `{"error": {"code": "CLAIM_NOT_FOUND", "message": "...", "details": {...}}}`.
- All config from environment variables via `pydantic-settings`. `.env.example` committed, `.env` never committed. No hardcoded URLs, paths or secrets.
- Structured JSON logging with a per-request `request_id` (middleware) returned in the `X-Request-ID` header.
- JWT auth (60 min expiry), bcrypt password hashing, role checks enforced on the server for every endpoint.
- File uploads: whitelist `application/pdf`, `image/jpeg`, `image/png`; max 10 MB; stored under UUID names; never served from a public static dir; served only through an authorised endpoint.
- Money stored as **integer paise** in the DB. Never floats for money. Formatted only at the UI edge.
- Alembic migrations from day one (no `create_all()` outside tests).
- `/api/v1/health` endpoint (checks DB connectivity).

**UI/UX** — see §14. Every screen handles loading, empty, error and success states. One design system. Accessible. Responsive.

**Tested** — see §17. Core logic has exact numerical unit tests. `make test` must pass before every commit.

**Scalable (to a sensible extent)**
- Stateless API (JWT, no server sessions) → horizontally scalable.
- Pagination on every list endpoint; DB indexes on foreign keys, `status`, `created_at`, `risk_score`.
- Slow work (AI extraction) runs off the request path (FastAPI `BackgroundTasks`); the client polls. Upgrade path (documented, not built): Celery/RQ + Redis.
- Storage behind `StorageBackend` interface (local now, S3 later). LLM behind `LLMProvider` interface (Gemini or Mock).
- Optimistic locking (`version` column) on claims so two adjusters can't overwrite each other's decision.
- Portable SQLAlchemy only — must run on SQLite (dev/tests) and Postgres (Docker) with only a `DATABASE_URL` change.

**Git**
- Conventional commits (`feat:`, `fix:`, `test:`, `chore:`, `docs:`, `refactor:`).
- Commit and push at the end of every phase, only after tests and lint pass.

---

## 3. Tech stack (fixed — do not substitute; new deps must be recorded in DECISIONS.md)

**Backend:** Python 3.12, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2.0 (sync), Alembic, SQLite (dev/test) / Postgres 16 (Docker), PyJWT, bcrypt, python-multipart, google-genai (Gemini SDK), rapidfuzz (fuzzy name matching), PyYAML, reportlab (sample document generation), pytest, httpx, pytest-cov, ruff.

**Frontend:** Vite, React, TypeScript (strict), Tailwind CSS, shadcn/ui, lucide-react, TanStack Query, React Router, React Hook Form + Zod, Recharts, sonner (toasts), openapi-typescript (generated API types), Vitest + Testing Library. Optional: Playwright (one e2e happy path).

**Infra (final phases only):** Docker, Docker Compose (api + web + postgres), GitHub Actions CI, Makefile.

---

## 4. Repository structure

```
claimclear/
├── AGENTS.md  DECISIONS.md  README.md  Makefile  .env.example  .gitignore
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini  alembic/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          config.py security.py logging.py errors.py deps.py
│   │   ├── db/            base.py session.py
│   │   ├── models/        user.py policy.py claim.py document.py event.py
│   │   ├── schemas/       auth.py policy.py claim.py document.py estimate.py analytics.py common.py
│   │   ├── repositories/  one per aggregate
│   │   ├── services/
│   │   │   ├── rules_engine/   engine.py depreciation.py rules_config.yaml
│   │   │   ├── claims.py       (orchestration + state machine)
│   │   │   ├── state_machine.py
│   │   │   ├── estimator.py
│   │   │   ├── risk.py
│   │   │   ├── consistency.py
│   │   │   ├── counterfactuals.py
│   │   │   ├── routing.py      (auto-approval decision)
│   │   │   └── analytics.py
│   │   ├── ai/            provider.py gemini.py mock.py prompts.py guardrails.py
│   │   ├── storage/       base.py local.py
│   │   ├── api/v1/        auth.py policies.py estimate.py claims.py documents.py adjuster.py analytics.py health.py
│   │   └── seed/          seed.py sample_docs.py
│   └── tests/             unit/ integration/ conftest.py
├── frontend/
│   └── src/
│       ├── api/           client.ts  schema.d.ts (generated)  hooks/
│       ├── components/ui/ (shadcn)   components/ (domain: StatusBadge, Money, Timeline, RiskBadge, PayoutBreakdown, CounterfactualCard, DocumentViewer, EmptyState, ErrorState, PageHeader...)
│       ├── features/      auth/ policies/ estimator/ claims/ adjuster/ analytics/
│       ├── layouts/       AppShell.tsx
│       ├── lib/           format.ts utils.ts
│       └── routes.tsx
├── docker-compose.yml              (Phase 5)
└── .github/workflows/ci.yml        (Phase 6)
```

---

## 5. Domain rules (policy-as-code)

All rules live in `backend/app/services/rules_engine/rules_config.yaml` with a `version` field (start at `"2026.1"`). Every decision stores the `rules_version` it was computed with. Rules are simplified but modelled on Indian motor own-damage practice.

**Depreciation by part category** (ignored entirely if the policy has the `ZERO_DEP` add-on):

| Category | Rate |
|---|---|
| `PLASTIC` / `RUBBER` / `NYLON` | 50% |
| `FIBREGLASS` | 30% |
| `GLASS` | 0% |
| `LABOUR` | 0% |
| `METAL` | by vehicle age at incident date (below) |

Metal by vehicle age: ≤6 months 0% · 6–12 months 5% · 1–2 yrs 10% · 2–3 yrs 15% · 3–4 yrs 25% · 4–5 yrs 35% · >5 yrs 40%.

**Compulsory deductible:** from policy (`deductible_paise`), default ₹2,000.

**Required documents:**
- `ACCIDENT` / `NATURAL_CALAMITY`: `REPAIR_INVOICE`, `DRIVING_LICENCE`. Plus `FIR` if claimed amount > ₹1,00,000.
- `THEFT`: `FIR`, `RC` (registration certificate), `DRIVING_LICENCE`.

**Hard rejections (outcome = REJECTED, computed before payout):**
- `POLICY_INACTIVE` — incident date outside policy start/end.
- `EXCLUDED_CAUSE` — cause in `[DRUNK_DRIVING, NO_VALID_LICENCE, COMMERCIAL_USE, RACING]`.
- `INCIDENT_IN_FUTURE` — incident date after today.

**Soft rule:** intimation more than 7 days after the incident → not rejected, but adds risk (see §6).

**Payout formulas**
- ACCIDENT / NATURAL_CALAMITY: `payable = max(0, min(IDV, Σ line.amount × (1 − dep_rate) − deductible))`.
- THEFT: `payable = IDV − deductible` (always routed to manual review).
- Compute in integer paise; round half-up per line.
- Outcome: `APPROVED` if payable == claimed, `PARTIALLY_APPROVED` if 0 < payable < claimed, `REJECTED` on a hard rule failure or payable == 0.

**Golden example (must be an exact unit test).** Policy: IDV ₹6,00,000, deductible ₹2,000, no add-ons. Vehicle age 2 yrs 8 months at incident.

| Item | Category | Amount | Rate | Deduction |
|---|---|---|---|---|
| Front bumper | PLASTIC | ₹20,000 | 50% | ₹10,000 |
| Headlamp assembly | GLASS | ₹15,000 | 0% | ₹0 |
| Bonnet | METAL | ₹30,000 | 15% | ₹4,500 |
| Labour | LABOUR | ₹20,000 | 0% | ₹0 |
| **Total** | | **₹85,000** | | **₹14,500** |

Payable = 85,000 − 14,500 − 2,000 = **₹68,500** → `PARTIALLY_APPROVED`.
Counterfactual with ZERO_DEP: 85,000 − 2,000 = **₹83,000** (+₹14,500).
Theft example: IDV ₹6,00,000 − ₹2,000 = **₹5,98,000**.

**Decision object (stored as JSON on the claim, returned by engine):**
```json
{
  "outcome": "PARTIALLY_APPROVED",
  "claimed_paise": 8500000, "payable_paise": 6850000,
  "lines": [{"description": "Front bumper", "category": "PLASTIC", "amount_paise": 2000000,
             "dep_rate": 0.5, "deduction_paise": 1000000, "clause": "4.2 Depreciation — plastic parts"}],
  "deductible_paise": 200000,
  "hard_rule_failures": [],
  "missing_documents": [],
  "rules_version": "2026.1"
}
```
Every line / failure carries a human-readable `clause` reference from the YAML.

The engine is a **pure function**: `evaluate(policy, claim_input, documents_present, today) -> Decision`. No DB, no I/O. `dry_run` is just calling it without persisting (used by the estimator and counterfactuals).

---

## 6. Risk score (0–100, capped)

| Signal | Points |
|---|---|
| Incident within 30 days of policy start | +30 |
| Duplicate document (SHA-256 matches a document on another claim) | +40 |
| Claimed amount > 80% of IDV | +15 |
| ≥2 other claims on this policy in last 12 months | +20 |
| Intimation > 7 days after incident | +15 |
| Consistency: vehicle number mismatch | +25 |
| Consistency: invoice dated before incident | +25 |
| Consistency: name mismatch (fuzzy ratio < 85) | +10 |
| Consistency: invoice total differs from claimed amount by > 5% | +15 |
| Any AI extraction confidence < 0.7 | +10 |

Levels: `LOW` 0–19, `MEDIUM` 20–49, `HIGH` ≥ 50. Store `risk_score`, `risk_level` and `risk_breakdown` (list of `{signal, points, detail}`). **Risk data is adjuster-only — never returned to customers.**

---

## 7. Cross-document consistency checks

Extracted fields per document type (AI returns JSON with a per-field confidence 0–1):
- `REPAIR_INVOICE`: garage_name, invoice_number, invoice_date, vehicle_reg, customer_name, line_items[{description, category, amount}], total.
- `DRIVING_LICENCE`: holder_name, licence_number, valid_until.
- `FIR`: fir_number, date, vehicle_reg, complainant_name, police_station.
- `RC`: owner_name, vehicle_reg, make_model.

Checks (each returns `{check, status: PASS|WARN|FAIL, source_a, value_a, source_b, value_b, message}`):
1. Vehicle reg: policy vs invoice / FIR / RC (normalise: uppercase, strip spaces and hyphens).
2. Name: policyholder vs invoice customer / DL holder / RC owner (rapidfuzz `token_sort_ratio` ≥ 85 passes).
3. Dates: invoice date ≥ incident date; FIR date within 3 days of incident.
4. Amount: invoice total vs claimed amount (≤ 5% diff passes).
5. Licence validity: DL `valid_until` ≥ incident date (FAIL → triggers `NO_VALID_LICENCE` review flag, not automatic rejection).

The adjuster sees these with both source documents side by side and the conflicting fields highlighted. The customer only sees a neutral message such as "We need to verify the vehicle number on your invoice."

---

## 8. Counterfactual explanations (deterministic)

Generate candidates by re-running `evaluate()` with exactly **one** change, keep only those that change the outcome, the payout, or auto-approval eligibility:
- Toggle each add-on the policy does not have (`ZERO_DEP`).
- Add each missing required document (→ "Upload your FIR and this claim becomes eligible for fast-track approval").
- For `POLICY_INACTIVE`: show the valid date range ("If the incident date is on or after 10 Feb 2026, the policy covers it — edit if this was a typo").
- For payout > auto-approval cap: no counterfactual (explain that large claims always get human review).

Shape: `{change, new_outcome, new_payable_paise, delta_paise, message}`. Numbers come from the engine; the LLM may only rephrase `message`.

---

## 9. Routing and auto-approval

After AI processing, a claim is `AUTO_APPROVED` only if **all** hold: no hard rule failure, no missing documents, all consistency checks PASS, `risk_score < 20`, `payable ≤ ₹50,000`, claim type ≠ THEFT. Missing documents → `NEEDS_INFO` (with the exact list). Otherwise → `UNDER_REVIEW` with an AI recommendation (`APPROVE` / `PARTIAL` / `REJECT` + reason, derived from engine outcome and risk level).

---

## 10. Claim state machine

```
DRAFT → SUBMITTED → AI_PROCESSING ─┬→ AUTO_APPROVED ─────────────────┐
                                   ├→ NEEDS_INFO → SUBMITTED          ├→ SETTLED
                                   └→ UNDER_REVIEW ─┬→ APPROVED ──────┤
                                                    ├→ PARTIALLY_APPROVED ┘
                                                    ├→ NEEDS_INFO
                                                    └→ REJECTED
```

- Implemented as an explicit transition table in `state_machine.py`; any other transition raises `InvalidTransition` → HTTP 409.
- Who can trigger: customer (DRAFT→SUBMITTED, NEEDS_INFO→SUBMITTED), system (SUBMITTED→AI_PROCESSING→…), adjuster (UNDER_REVIEW→decisions, approved→SETTLED).
- Every transition appends a row to `claim_events` (append-only: never updated or deleted) with actor, role, from/to, note, timestamp. The customer timeline is rendered from this table.
- SLA: `sla_due_at` set on entering `UNDER_REVIEW` (+48h) and `NEEDS_INFO` (+7 days for the customer). Shown as a countdown; breached SLAs are highlighted in the queue.
- Adjuster decisions require a reason (min 10 chars). If the adjuster's decision differs from the AI recommendation, set `ai_overridden = true` (feeds the AI–human agreement metric).

---

## 11. AI layer

`LLMProvider` interface (`ai/provider.py`):
- `extract_document(file_bytes, mime_type, doc_type) -> ExtractionResult` (fields + per-field confidence)
- `explain_decision(decision, counterfactuals, lang: "en"|"hi"|"kn") -> str`
- `summarize_for_adjuster(claim_context) -> str`

Implementations:
- `GeminiProvider` — uses `google-genai`; model from env `GEMINI_MODEL` (default `gemini-2.5-flash`); API key from `GEMINI_API_KEY`. Use structured JSON output (response schema) for extraction. 30s timeout, 2 retries with exponential backoff.
- `MockProvider` — deterministic, no network. Returns pre-baked extraction for the seeded sample documents (keyed by SHA-256) and template-based explanations. Selected by `LLM_PROVIDER=mock`, and used automatically as fallback if Gemini fails (log a warning and set `ai_fallback_used = true` so the UI can show a subtle "AI assist unavailable — please verify fields" notice).

Rules:
- All prompts in `ai/prompts.py`, each with a version string.
- **Explanation guardrail** (`ai/guardrails.py`): every ₹ amount in the generated text must exist in the decision/counterfactual data; if not, discard the LLM text and use the template explanation. Unit-test this.
- The explanation prompt receives only the decision JSON and counterfactuals — never raw documents or other customers' data.
- Never log full document contents or API keys.

---

## 12. Data model

- `users`: id, name, email (unique), password_hash, role, created_at.
- `policies`: id, policy_number (unique), user_id FK, vehicle_reg, make_model, manufacture_date, idv_paise, deductible_paise, addons (JSON list), start_date, end_date.
- `claims`: id, claim_number (unique, e.g. `CLM-2026-00042`), policy_id FK, user_id FK, type, cause, status, incident_date, intimation_date, description, claimed_paise, payable_paise, decision (JSON), counterfactuals (JSON), consistency (JSON), risk_score, risk_level, risk_breakdown (JSON), ai_recommendation (JSON), ai_overridden (bool), ai_fallback_used (bool), rules_version, assigned_adjuster_id FK nullable, sla_due_at, version (int, optimistic lock), created_at, updated_at. Indexes: status, user_id, policy_id, risk_score, created_at.
- `claim_line_items`: id, claim_id FK, description, category, amount_paise, source (`USER`|`AI`).
- `documents`: id, claim_id FK, doc_type, original_filename, storage_key, mime_type, size_bytes, sha256 (indexed), extraction_status (`PENDING`|`DONE`|`FAILED`), extracted (JSON), min_confidence, created_at.
- `claim_events`: id, claim_id FK, from_status, to_status, actor_id nullable (null = system), actor_role, note, created_at.

---

## 13. API (prefix `/api/v1`)

| Method & path | Role | Purpose |
|---|---|---|
| POST `/auth/login` · GET `/auth/me` | any | JWT login, current user |
| GET `/policies` · GET `/policies/{id}` | customer (own) | Policies |
| POST `/estimate` | customer | Dry-run estimator → decision + counterfactuals (nothing persisted) |
| POST `/claims` | customer | Create DRAFT |
| PATCH `/claims/{id}` | customer (own, DRAFT/NEEDS_INFO) | Update incident details / line items |
| POST `/claims/{id}/documents` | customer (own) | Upload (validates type/size, computes SHA-256, triggers extraction) |
| GET `/documents/{id}/file` | owner or adjuster | Stream file |
| POST `/claims/{id}/submit` | customer (own) | DRAFT/NEEDS_INFO → SUBMITTED → background processing |
| GET `/claims` | customer: own · adjuster: all | Paginated, filter by status/type/risk, sort |
| GET `/claims/{id}` | owner or adjuster | **Role-specific schema**: `ClaimCustomerView` vs `ClaimAdjusterView` |
| GET `/claims/{id}/events` | owner or adjuster | Timeline |
| GET `/claims/{id}/explanation?lang=en` | owner or adjuster | AI explanation (cached per lang) |
| POST `/adjuster/claims/{id}/decision` | adjuster | `{decision, approved_paise?, reason, version}` → 409 on stale version |
| POST `/adjuster/claims/{id}/request-info` | adjuster | `{documents_needed[], message, version}` |
| POST `/adjuster/claims/{id}/settle` | adjuster | APPROVED/PARTIALLY_APPROVED/AUTO_APPROVED → SETTLED |
| GET `/adjuster/claims/{id}/summary` | adjuster | AI summary |
| GET `/analytics/summary` | adjuster | KPIs + chart data |
| GET `/health` | public | Liveness + DB check |

Conventions: pagination `?page=1&page_size=20` (max 100) → `{items, total, page, page_size}`. A customer requesting another customer's resource gets **404** (not 403). All timestamps UTC ISO-8601; dates as `YYYY-MM-DD`.

---

## 14. Frontend design system and UX rules

**Brand:** "ClaimClear". Calm, trustworthy, modern fintech. Original design — do not imitate any real insurer's branding.

**Tokens (Tailwind theme + shadcn CSS variables):**
- Primary: indigo (`indigo-600` actions, `indigo-50` tints). Neutral: slate. Success: emerald. Warning: amber. Danger: rose. Info: sky.
- Font: Inter (fallback system-ui). Type scale: 12 / 14 / 16 / 20 / 24 / 30. Body 14–16px.
- Spacing on a 4/8px grid. Radius: 8px inputs, 12px cards. Subtle shadows (`shadow-sm`), 1px slate-200 borders.
- Status badge colours: DRAFT slate · SUBMITTED/AI_PROCESSING sky · NEEDS_INFO amber · UNDER_REVIEW indigo · AUTO_APPROVED/APPROVED/SETTLED emerald · PARTIALLY_APPROVED teal · REJECTED rose. Risk: LOW emerald · MEDIUM amber · HIGH rose.

**UX rules (apply to every screen):**
1. Every data view has four states: **loading** (skeletons shaped like the content, not spinners), **empty** (illustration-free icon + one-line explanation + primary action), **error** (plain message + retry), **success**.
2. One primary action per screen, visually dominant; secondary actions are outline/ghost.
3. Clear hierarchy: page header (title + one-line description + primary action), then content in cards.
4. Forms: labels always visible, inline validation on blur, helpful error text, disabled submit while pending, never lose user input on error.
5. Feedback: toast on every mutation result; confirmation dialog only for irreversible actions (reject claim, submit claim).
6. Money always via `formatINR()` → `₹6,00,000` (Intl `en-IN`, lakh grouping). Dates via `formatDate()` → `5 Mar 2026`. Relative times for timelines ("2 hours ago" with exact time on hover).
7. Accessibility: semantic HTML, every input labelled, visible focus rings, keyboard navigable, WCAG AA contrast, `aria-live` for async status changes, colour is never the only signal (badges have text).
8. Responsive: works at 375px; sidebar collapses to a sheet/hamburger on mobile; tables become stacked cards on mobile.
9. Copy: plain, human, no jargon to customers ("We've received your claim" not "Claim entity persisted"). Explain insurance terms with tooltips (IDV, deductible, depreciation).
10. Async AI work: show a friendly progress state ("Reading your invoice…") and poll every 2s via TanStack Query until done.

**App shell:** left sidebar (logo, role-based nav, user menu with logout), top bar with page title on mobile, content max-width 1200px.

---

## 15. Screens (9)

**Customer**
1. **Login** — email/password, plus two "Try demo" buttons (Customer / Adjuster) that fill seeded credentials. Clean split layout with a short product value statement.
2. **Home / My policies** — greeting, policy cards (vehicle, reg number, IDV, add-on chips, active dates, status), recent claims list with status badges, primary CTAs "Check coverage" and "File a claim".
3. **Coverage estimator** ⭐ — choose policy, claim type, cause, incident date, add rough line items (description, category select, amount). Live result panel: estimated payout (large number), breakdown table, deductions explained, counterfactual cards. CTA "File this claim" pre-fills screen 4.
4. **New claim wizard** — 4 steps with a progress indicator: (1) Policy & incident, (2) Documents: drag-and-drop upload per required doc type with a checklist, AI extraction progress, then extracted fields shown for confirm/edit (AI-filled fields marked with a subtle sparkle icon + confidence hint), (3) Review everything, (4) Submitted confirmation with claim number and "what happens next".
5. **My claims** — filterable list (status tabs, search by claim number), pagination, empty state.
6. **Claim detail** ⭐⭐ HERO — header (claim number, status badge, payable vs claimed), vertical **timeline** from events, **payout breakdown** table with clause tooltips, **counterfactual cards** ("What would change this"), plain-language AI explanation with language toggle (EN / हिंदी / ಕನ್ನಡ), documents list, and when NEEDS_INFO a prominent action panel to upload the missing documents and resubmit. Show SLA "Decision expected by …".

**Adjuster**
7. **Claims queue** — table sorted by risk then age: claim number, customer, type, amount, risk badge, status, SLA countdown (red when breached), assigned to. Filters (status, risk, type), pagination.
8. **Claim review** ⭐⭐ HERO — two-pane layout. Left: document viewer with tabs per document and extracted fields; mismatched fields highlighted in rose with the conflicting value from the other document shown alongside. Right (sticky): AI summary, consistency check list (PASS/WARN/FAIL icons), risk score with breakdown bars, rules-engine breakdown, AI recommendation card, decision panel (Approve / Partial with amount / Reject / Request info) with required reason, and a warning if overriding the AI recommendation. Handle 409 stale version gracefully ("This claim was updated by someone else — reload").
9. **Analytics dashboard** — KPI tiles (total claims, auto-approval rate, avg turnaround hours, AI–human agreement rate, total payout), claims by status (bar), claims over time (line, last 60 days), top rejection / deduction reasons.

---

## 16. Seed data (`make seed`, idempotent)

- Demo accounts (also shown on the login screen's demo buttons): customer `priya@demo.in` / `Demo@1234`, adjuster `arjun@demo.in` / `Demo@1234`. Plus 4 more customers and 1 more adjuster with realistic Indian names.
- 8 policies with realistic cars (e.g. Hyundai Creta, Maruti Baleno, Tata Nexon, Honda City), Karnataka/Maharashtra reg numbers, IDVs ₹4–12 lakh, some with ZERO_DEP.
- ~25 claims spread across every status over the last 60 days, including:
  - the **golden claim** (₹85,000 → ₹68,500, PARTIALLY_APPROVED) for Priya;
  - an UNDER_REVIEW claim with a **vehicle number mismatch** (invoice says KA01AB1284, policy KA01AB1234) → HIGH risk;
  - a NEEDS_INFO claim missing its FIR;
  - a REJECTED claim (POLICY_INACTIVE);
  - a THEFT claim UNDER_REVIEW;
  - several small AUTO_APPROVED and SETTLED claims (so analytics look real);
  - at least one claim where the adjuster overrode the AI.
- `seed/sample_docs.py` generates realistic sample PDFs with reportlab into `backend/sample_docs/`: `invoice_clean.pdf`, `invoice_mismatch.pdf`, `fir_sample.pdf`, `dl_sample.pdf`, `rc_sample.pdf`. MockProvider has pre-baked extraction for each (by SHA-256). These are what I'll upload in the live demo.

---

## 17. Testing requirements

**Backend (pytest, SQLite in-memory/temp file, MockProvider)**
- Rules engine: golden example exact (₹68,500), ZERO_DEP (₹83,000), theft (₹5,98,000), every depreciation age bracket boundary, POLICY_INACTIVE, EXCLUDED_CAUSE, payout floor at 0 and cap at IDV, paise rounding.
- State machine: every allowed transition; illegal transitions raise; events appended.
- Risk: each signal individually + cap at 100 + level thresholds.
- Consistency: reg normalisation, fuzzy name pass/fail, date and amount checks.
- Counterfactuals: zero-dep delta, missing-document eligibility, no counterfactual when nothing changes.
- Routing: auto-approve true/false cases (incl. ₹50,000 boundary).
- Guardrail: rejects explanation containing an amount not in the data.
- API integration: login, full happy path (create → upload → submit → processed), customer cannot read another customer's claim (404), customer view never contains risk fields, adjuster decision, stale version → 409, upload rejects bad type / oversize, pagination.
- Coverage target ≥ 85% for `services/`.

**Frontend (Vitest + Testing Library)**
- `formatINR` / `formatDate`, `StatusBadge`, wizard step validation, PayoutBreakdown renders lines and totals, ErrorState retry calls handler.

**Optional:** Playwright e2e — customer files the golden claim and sees ₹68,500.

---

## 18. Git workflow

- `main` branch only (solo, time-boxed). Commit at the end of each phase (and at stable sub-steps) with conventional messages.
- Before every commit: `make lint` and `make test` must pass.
- Push to `origin main` after every phase.
- `.gitignore` covers: `.env`, `*.db`, `uploads/`, `__pycache__/`, `.venv/`, `node_modules/`, `dist/`, `.coverage`, `htmlcov/`, `.pytest_cache/`, `playwright-report/`.

---

## 19. Makefile targets

`make install` · `make dev` (backend :8000 + frontend :5173) · `make migrate` · `make seed` · `make test` (backend + frontend) · `make lint` (ruff + eslint + tsc) · `make types` (regenerate frontend API types from OpenAPI) · `make docker-up` (Phase 5).

---

## 20. Working agreement for the agent

- Follow this file (already in context — never re-read it with a tool). Stay within the current phase's scope.
- Briefly plan, then implement, then **run tests and lint and fix failures before reporting done**. Never claim something works without running it.
- Don't ask me questions unless truly blocked; make the reasonable choice and record it in `DECISIONS.md` (decision · alternatives · why). I will be questioned on these in a viva.
- Don't add dependencies outside §3 without recording why in `DECISIONS.md`.
- Never commit secrets, `.env`, DB files or uploads.
- End every phase with a short report: what was built, how to run it, test results (counts + coverage), known gaps, and the commit hash pushed.
