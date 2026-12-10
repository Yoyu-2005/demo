# Frontend notes

## API behaviour worked around or worth knowing
- No endpoint edits extracted document fields. The wizard shows them read-only with a "I have checked" box;
  the only correction offered is "Use invoice amounts" (PATCH line items), plus replacing the file.
- `APPROVE` pays the full claimed amount, skipping depreciation and deductible (DECISIONS.md #17). The panel
  says so, and starts on the AI recommendation so this is never the default for a reduced claim.
- `decision_reason` also carries the request-info message; the detail page hides the duplicate.
- After an adjuster decision, counterfactuals still compare against the rules-engine figure, not the approved one.

## Frontend choices
- `VITE_API_URL` is accepted with or without `/api/v1`. The root `.env` defines it twice and the last one wins.
- The JWT is kept in `localStorage`: simple, but readable by any injected script. An httpOnly cookie is the upgrade.
- Required documents come from `POST /estimate` (`missing_documents`), so the UI holds no copy of the rules.
- The coverage estimator is step 1 of the claim wizard, not a separate screen.
