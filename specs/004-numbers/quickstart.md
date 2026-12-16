# Quickstart Validation Guide: Provider-Supplied Number Usage Persistence

**Feature**: `004-numbers` | **Spec**: [spec.md](./spec.md) | **Data Model**: [data-model.md](./data-model.md) | **Contract**: [contracts/openapi.yaml](./contracts/openapi.yaml)

## Prerequisites

- Local PostgreSQL 18.7 running via Docker Compose (`docker compose up -d db`) with both `quierounsms_dev` and `quierounsms_test` initialized.
- Project virtual environment installed (`uv sync` or `.venv/bin/pytest` available).
- Environment variables configured:
  - `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_dev`
  - `TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_test`

## 1. Migration Upgrade & Reversibility Check (`SC-004`)

Run Alembic upgrade, downgrade one revision, and re-upgrade against PostgreSQL 18.7:

```bash
.venv/bin/alembic upgrade head
.venv/bin/alembic downgrade 005_add_session_revoked_at
.venv/bin/alembic upgrade head
```

**Expected outcomes**:
- After `upgrade head`: `services`, `providers`, and `numbers` tables exist with all foreign keys (`ON DELETE RESTRICT`), unique constraints, `CHECK` constraints, and indexes defined in [data-model.md](./data-model.md); `identity_purchase_history_entries` no longer exists.
- After `downgrade 005_add_session_revoked_at`: `numbers`, `providers`, and `services` are removed and `identity_purchase_history_entries` is restored cleanly.
- After re-`upgrade head`: schema returns cleanly to the target `006_replace_purchase_history_with_numbers` revision.

## 2. Unit Tests — ORM Normalization & Validation (`US1`, `US2`)

```bash
.venv/bin/pytest tests/unit/
```

**Expected outcomes**:
- `Service(name="  Google  ")` normalizes `name` to `"google"`; blank/whitespace-only names raise `ValueError`.
- `Provider(name="  Grizzly_SMS ", alias="  Grizzly Provider  ")` normalizes `name` to `"grizzly_sms"` and trims `alias` to `"Grizzly Provider"` (preserving display casing); blank names or aliases raise `ValueError`.
- `Numbers` accepts raw provider phone strings verbatim (e.g., `"525512345678"` without `+`), exact non-negative `Decimal` prices including `Decimal("0")`, and uppercase 3-letter ISO 4217 currencies (`"MXN"`, `"USD"`), while rejecting negative prices, invalid currency codes (`"mx"`, `"123"`, `"MEXICO"`), or blank phone numbers / activation IDs.
- Existing `IdentityService` and `SessionService` unit tests pass with legacy placeholder purchase-history methods removed.

## 3. PostgreSQL Integration Tests — Persistence, Constraints, Reuse & Retirement (`US1`, `US2`, `US3`)

```bash
.venv/bin/pytest tests/integration/
```

**Expected outcomes**:
- **US1 (Structured recording & integrity)**: Valid `Numbers` rows persist linked to guest and registered `Identity`, `Service`, and `Provider` rows with `created_at` timestamps; invalid foreign keys, direct-SQL negative prices, bad currencies, or blank text values are rejected by PostgreSQL constraints (`IntegrityError`).
- **US2 (Extensible registries & number recycling)**:
  - Adding arbitrary new `Service` and `Provider` rows works without migrations; duplicate names differing only by case/whitespace are blocked by `uq_services_name` / `uq_providers_name`; two providers MAY share the same `alias`.
  - The exact same raw `phone_number` can be persisted multiple times across the same identity, different identities, different services, and different providers, and queried in chronological order by `created_at`.
  - Duplicate `provider_activation_id` values are permitted across rows.
  - Attempting to delete an `Identity`, `Service`, or `Provider` referenced by a `Numbers` fails with `IntegrityError` (`ON DELETE RESTRICT`).
- **US3 (Placeholder retirement, logout preservation & OpenAPI parity)**:
  - `GET /me/purchase-history` and `POST /me/purchase-history` are absent (`404`), and zero new HTTP routes are exposed.
  - Logging out an active session (`DELETE /session`) revokes the session credential while preserving the identity and all linked `Numbers` rows intact.
  - `tests/integration/test_openapi_parity.py` confirms live FastAPI `app.openapi()` matches root `openapi.yaml` (synced with [contracts/openapi.yaml](./contracts/openapi.yaml), version `0.4.0`) with zero drift.

## 4. Full Docker Test Suite & ERD Inspection (Optional Local Check)

```bash
./scripts/run-docker-tests.sh
```

And inspect SchemaSpy ERD (`docker compose up -d schemaspy erd-ui`) at `http://localhost:8081` to confirm `identities`, `services`, `providers`, and `numbers` relationships render cleanly with `identity_purchase_history_entries` gone.
