# Quickstart Validation Guide: Provider-Supplied Number Usage Persistence

**Feature**: `004-numbers` | **Spec**: [spec.md](./spec.md) | **Data Model**: [data-model.md](./data-model.md) | **Contract**: [contracts/openapi.yaml](./contracts/openapi.yaml)

## Prerequisites

- Local PostgreSQL 18.7 running via Docker Compose (`docker compose up -d db`) with both `quierounsms_dev` and `quierounsms_test` initialized.
- Project virtual environment installed (`uv sync` or `.venv/bin/pytest` available).
- Environment variables configured:
  - `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_dev`
  - `TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_test`
  - `GRIZZLY_SMS_API_KEY=<provider-api-key>` (optional for persistence tests; loaded via `Settings`)

## 1. Migration Upgrade & Reversibility Check (`SC-004`)

Run Alembic upgrade, downgrade one revision, and re-upgrade against PostgreSQL 18.7:

```bash
.venv/bin/alembic upgrade head
.venv/bin/alembic downgrade 005_add_session_revoked_at
.venv/bin/alembic upgrade head
```

**Expected outcomes**:
- After `upgrade head`: `services` and `numbers` tables exist with all foreign keys (`ON DELETE RESTRICT`), unique constraints, `CHECK` constraints, and indexes defined in [data-model.md](./data-model.md); neither `identity_purchase_history_entries` nor a `providers` table exists.
- After `downgrade 005_add_session_revoked_at`: `numbers` and `services` are removed and `identity_purchase_history_entries` is restored cleanly.
- After re-`upgrade head`: schema returns cleanly to the target `006_add_numbers_tables` revision.

## 2. Unit Tests — ORM Normalization, Provider Registry & Validation (`US1`, `US2`)

```bash
.venv/bin/pytest tests/unit/
```

**Expected outcomes**:
- `Service(name="  Google  ")` normalizes `name` to `"google"`; blank/whitespace-only names raise `ValueError`.
- `SmsProvider.GRIZZLY_SMS == "grizzly_sms"` (`display_name == "GrizzlySMS"`), and `Settings().get_provider_api_key(SmsProvider.GRIZZLY_SMS)` loads `GRIZZLY_SMS_API_KEY` from the environment.
- `Numbers` accepts codebase-defined `SmsProvider` values (rejecting blank or unsupported providers), raw provider phone strings verbatim (e.g., `"525512345678"` without `+`), exact non-negative `Decimal` prices including `Decimal("0")`, and uppercase 3-letter ISO 4217 currencies (`"MXN"`, `"USD"`), while rejecting negative prices, invalid currency codes (`"mx"`, `"123"`, `"MEXICO"`), or blank phone numbers / activation IDs.
- Existing `IdentityService` and `SessionService` unit tests pass with legacy placeholder purchase-history methods removed.

## 3. PostgreSQL Integration Tests — Persistence, Constraints, Reuse & Retirement (`US1`, `US2`, `US3`)

```bash
.venv/bin/pytest tests/integration/
```

**Expected outcomes**:
- **US1 (Structured recording & integrity)**: Valid `Numbers` rows persist linked to guest and registered `Identity` and `Service` rows with `provider = "grizzly_sms"` and `created_at` timestamps; invalid foreign keys, direct-SQL negative prices, bad currencies, unnormalized `provider`, or blank text values are rejected by PostgreSQL constraints (`IntegrityError`).
- **US2 (Extensible services & number recycling)**:
  - Adding arbitrary new `Service` rows works without migrations; duplicate names differing only by case/whitespace are blocked by `uq_services_name`.
  - The exact same raw `phone_number` can be persisted multiple times across the same identity, different identities, and different services, and queried in chronological order by `created_at`.
  - Duplicate `provider_activation_id` values are permitted across rows.
  - Attempting to delete an `Identity` or `Service` referenced by a `Numbers` row fails with `IntegrityError` (`ON DELETE RESTRICT`).
- **US3 (Placeholder retirement, logout preservation & OpenAPI parity)**:
  - `GET /me/purchase-history` and `POST /me/purchase-history` are absent (`404`), and zero new HTTP routes are exposed.
  - Logging out an active session (`DELETE /session`) revokes the session credential while preserving the identity and all linked `Numbers` rows intact.
  - `tests/integration/test_openapi_parity.py` confirms live FastAPI `app.openapi()` matches root `openapi.yaml` (synced with [contracts/openapi.yaml](./contracts/openapi.yaml), version `0.4.0`) with zero drift.

## 4. Full Docker Test Suite & ERD Inspection (Optional Local Check)

```bash
./scripts/run-docker-tests.sh
```

And inspect SchemaSpy ERD (`docker compose up -d schemaspy erd-ui`) at `http://localhost:8081` to confirm `identities`, `services`, and `numbers` relationships render cleanly with `identity_purchase_history_entries` gone.
