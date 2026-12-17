# General commitment test planning

The local UI now offers a Test planning section for each extracted statement. After a confirmation/correction, deterministic rules route the latest reviewed fields to collection, sharing, consent, withdrawal, deletion, retention or an unsupported fallback. Multiple capabilities can be suggested for one statement. This is a capability/evidence planning layer, not a general test generator or a validated semantic mapper.

Each plan preserves the source snapshot, original extraction, full latest review and revision, conditions, exceptions, timing and unresolved references. It describes the behavior to investigate, required evidence, observability limits and prerequisites. The plan explicitly retains the interpretation's modality; a declared practice is not converted to an obligation or an automatic pass/fail assertion. Unknown modalities, missing actions and unresolved references block executable routing.

## Available capabilities

- Collection/sharing: plan authorized synthetic inputs, field metadata, destinations and recipient/purpose evidence. The exact email-only receipt sample now has a synthetic collection adapter; other collection and all sharing workflows lack executable adapters. Destinations alone do not prove sale, purpose, legal identity or onward disclosure.
- Consent: compare processing across unset/rejected/accepted states. The exact reviewed consent sample is executable through the synthetic consent adapter. Other interpretations (including OpenAI paraphrases) receive planning guidance, not automatic coercion to that template.
- Withdrawal: plan an accept-then-withdraw workflow and subsequent processing observations. No withdrawal adapter is implemented.
- Deletion/retention: require backend/lifecycle evidence and explicit timing/scope. UI confirmations or short browser traces cannot establish complete deletion or long-term retention.
- Unmapped actions: unsupported, with clarification/evidence prerequisites.

A synthetic consent or collection panel appears only when its adapter accepts the reviewed statement. Other cards no longer present irrelevant cookie-test controls. Public or authenticated execution remains disabled. Manual approval of broader statement-to-adapter mappings is not implemented by this increment.

## API and export

`GET /v1/reports/{jid}/candidates/{cid}/test-plan` computes the plan from the latest saved review. `?download=true` returns a JSON attachment. Session ownership applies; there is no mutation or execution side effect. Plans are recomputed after review changes, and the UI discards stale overlapping fetches. No new model calls or dependencies. Contract: `packages/schemas/test-planning/v1.0.0/StatementTestPlan.json`.

## Reproduce

Use the Rules synthetic sample, review its statements and inspect Test planning. The cookie statement offers the existing synthetic preview; sharing and retention show the missing adapter/evidence requirements. For a collection/deletion example paste “We collect email addresses. We delete account data after 30 days.”, confirm each interpretation and download its plan. Model-derived statements use the same reviewed-field routing without invoking the provider again.

## Change log and unresolved work

2026-11-25: Codex implemented typed planning contracts, deterministic capability catalog, session-scoped endpoint/export, Vue planning cards, review-change refresh and regression coverage. Original extractions remain intact. No claims of general semantic correctness, independent validation, compliance or completed MVP 2. Routing is English keyword-based and can miss alternative wording. Unsupported statuses are intentional. Unresolved: independent labels, human-approved broader mappings, new adapters, authenticated/public execution controls and independent security/usability evaluation.

## Executed validation

2026-11-25: full suite passed **320 tests and 6 subtests** in 50.25 seconds, with the existing Starlette/AnyIO warning. New unit/API tests cover capability families, missing adapters, unresolved context, preserved exceptions/negation/timing, review exclusion/revision, session isolation and plan downloads. The mobile browser test confirms collection/deletion plans without cookie-test controls; the real synthetic consent path still passes. Screenshot `artifacts/general-test-planning.png` was visually inspected. Ruff, strict mypy (18 files), Vue typecheck and Vite build passed. These are software checks, not independently measured semantic accuracy.
