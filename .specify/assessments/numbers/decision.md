# Decision: Provider-Supplied Number Usage Persistence

- **Slug**: numbers
- **Decided**: 2026-12-14
- **Verdict**: go
- **Artifacts reviewed**: intake.md | research.md | problem.md | concept.md

## Scorecard

| Criterion | Rating | Justification |
|-----------|--------|---------------|
| Problem validity | strong | Core MVP requirement confirmed by the product owner; today the backend only has a free-text `identity_purchase_history_entries` placeholder and cannot persist structured provider-supplied number usage, pricing/currency, or activation references. |
| Evidence strength | adequate | Internal codebase, constitution, blast-radius inspection (`me.py`, `openapi.yaml`, service/repository, tests), and all product clarifications are directly verified; external SMS-provider payload contracts and traffic volumes remain unverified (overall research confidence: medium). |
| Value vs. inaction | strong | Retires misleading placeholder persistence and `/me/purchase-history` contract entries while pre-launch blast radius is minimal, establishing a clean persistence foundation ahead of MVP purchase and provider-integration features. |
| Feasibility / appetite | strong | Option B fits comfortably in a `small` appetite (2–3 days) with tightly bounded deliverables (schema, Alembic migration, SQLAlchemy models, plus placeholder removal and test/OpenAPI cleanup) and zero new HTTP endpoints. |
| Strategic fit | strong | Matches the QuieroUnSMS reseller charter (external provider numbers, no owned inventory), PostgreSQL 18.7 / SQLAlchemy / Alembic stack, Constitution Principle VI (OpenAPI parity on placeholder removal), and Principle IV/V (minimal fields + explicit v1 retention stance). |
| Risk posture | adequate | Key risks (pre-provider schema churn, breaking `/me/purchase-history` callers/tests, raw phone string variance across future providers) are identified and bounded by capturing price, currency code, provider activation ID, and `created_at`, normalizing service names, and coordinating OpenAPI/test cleanup. |

## Verdict & Rationale

**Go.** The problem is concrete and directly blocks structured persistence for the core MVP build, evidence from the repository and product owner is sufficient (all intake, research, and problem open questions are resolved), and **Option B — Extensible service registry + number usage records** delivers durable reseller semantics within a `small` appetite. Retiring the obsolete `identity_purchase_history_entries` table and its `/me/purchase-history` placeholder endpoints now avoids accumulating further technical and contract debt before SMS provider integration begins. Remaining implementation-level details (such as currency code format and numeric precision for price) belong cleanly in `/speckit-specify`.

## If needs-clarification

_Not applicable._

## If go — Handoff to `/speckit-specify`

- **Problem**: QuieroUnSMS lacks structured persistence for recording which third-party SMS-provider temporary phone numbers a user used, for which normalized service, at what price and currency, and under which provider activation ID — currently relying on an unstructured free-text purchase-history placeholder.
- **Chosen approach**: **Option B — Extensible service registry + number usage records**:
  - Replace `identity_purchase_history_entries` (clean destructive drop acceptable for pre-launch MVP) with an extensible registry of canonical, lowercase-trimmed readable service names (e.g., `google`, `facebook`, `youtube`, `other`) paired with timestamped number-usage records linked to `identities.id`.
  - Each number-usage record stores: user identity (`identities.id`), service reference, raw provider phone number string (no E.164 enforcement), `price`, `currency` code (separate column), `provider_activation_id`, and `created_at`.
  - Allow repeated usage of the same phone number over time by the same user, different users, or across different services.
  - Deliver only the database schema, Alembic migration, and SQLAlchemy models (plus TDD tests for schema/models/migrations) — expose **no new HTTP API endpoints**.
  - In the same change set, cleanly remove the obsolete placeholder `GET/POST /me/purchase-history` endpoints, their `openapi.yaml` paths/schemas, obsolete `IdentityService`/`IdentityRepository` placeholder methods, and affected tests so OpenAPI contract parity and Pytest suites remain green.
- **In scope / out of scope**:
  - **In**: Database schema, Alembic migration (upgrade/downgrade, dropping `identity_purchase_history_entries`), SQLAlchemy models, lowercase-trimmed canonical service names, raw phone string storage, price + currency code + provider activation ID + `created_at`, removal of obsolete `/me/purchase-history` placeholder code/OpenAPI/tests, TDD test coverage, and Constitution compliance checklist (v1 "keep indefinitely" retention stance + Principles IV & V).
  - **Out**: New HTTP API endpoints; SMS provider integration (Grizzly SMS, etc.) or provider code mapping tables; phone number inventory management or public catalog (`specs/002-phone-numbers` is a separate future feature); service categories/hierarchies; E.164 phone parsing/validation; payment/billing/SMS-message links; automated retention/privacy deletion; migrating old placeholder rows.
- **Success metrics**:
  - 100% of legacy free-text purchase-history placeholder artifacts (table, model, service/repo methods, `/me/purchase-history` endpoints, OpenAPI entries, obsolete tests) removed with Pytest and OpenAPI parity passing.
  - Same phone number can be recorded across repeated uses (same user, different users, different services) ordered by `created_at`, and new provider services can be persisted without schema migrations.
  - Clean PostgreSQL 18.7 bootstrap + upgrade/downgrade migrations succeed deterministically and render cleanly in the local ERD workflow.
- **Carried-forward open questions** (for `/speckit-specify` refinement, non-blocking):
  - Currency code format/constraint (e.g., ISO 4217 3-character uppercase like `MXN`/`USD`) and numeric precision/scale for `price` (and non-negative constraint).
  - Whether `provider_activation_id` should be non-unique (to remain safe across multiple future SMS providers) or scoped uniquely.
  - Exact delete behavior when referencing `identities.id` and the service registry (e.g., `ON DELETE RESTRICT` matching existing `identities` child tables).
