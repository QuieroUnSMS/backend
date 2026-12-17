---

description: "Task list for Provider-Supplied Number Usage Persistence"
---

# Tasks: Provider-Supplied Number Usage Persistence

**Input**: Design documents from `/specs/004-numbers/`

**Prerequisites**: `plan.md` (required), `spec.md` (required for user stories), `research.md`, `data-model.md`, `contracts/openapi.yaml`, `quickstart.md`

**Tests**: Included — required by Constitution Principle I (Test-Driven Development is non-negotiable). Write tests FIRST and verify they FAIL before implementing production code.

**Organization**: Tasks are grouped by user story (`US1` → `US2` → `US3`) to enable independent implementation, testing, and incremental delivery.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`)
- Exact repository-relative file paths and verbatim schema constraints from `specs/004-numbers/data-model.md` are included in descriptions

## Path Conventions

- Single-project backend layout at repository root: `src/app/`, `tests/unit/`, `tests/integration/`, `alembic/`, `openapi.yaml`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify baseline environment, PostgreSQL 18.7 availability, existing test suite, and Alembic revision head before making changes

- [X] T001 Verify Python 3.15.2 environment, PostgreSQL 18.7 dev/test database connectivity, baseline passing Pytest suite (`tests/unit/`, `tests/integration/`), and current Alembic head revision `005_add_session_revoked_at` (`alembic/versions/005_add_session_revoked_at.py`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Ensure shared test harness supports isolated PostgreSQL persistence and Alembic migration verification for all user stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 Inspect `tests/conftest.py` and confirm `engine` / `db_session` fixtures cleanly drop/create all `Base.metadata` tables and isolate transactions against `TEST_DATABASE_URL` without conflicting with Alembic migration round-trip tests

**Checkpoint**: Foundation ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Record provider-supplied number usage for a user (Priority: P1) 🎯 MVP

**Goal**: Persist structured `Numbers` (`numbers`) records linked to existing guest/registered `Identity` (`identities`), `Service` (`services`), and `Provider` (`providers`) records with verbatim raw `phone_number`, exact non-negative decimal `price`, 3-letter uppercase ISO 4217 `currency`, non-unique `provider_activation_id`, and `created_at`, enforcing all required fields and value constraints at both ORM and PostgreSQL levels (`FR-001`–`FR-005`, `FR-008`–`FR-010`)

**Independent Test**: Create a guest and registered `Identity`, a `Service`, and a `Provider`; insert `Numbers` rows with valid attributes (including `price = Decimal("0")` and fractional decimals like `Decimal("0.0850")`); query back to confirm every attribute and `created_at` persisted accurately; verify invalid writes (missing/blank fields, unknown FK, negative `price`, malformed `currency`) are rejected by both ORM validation and PostgreSQL constraints

### Tests for User Story 1 (write FIRST — confirm FAIL before implementation) ⚠️

- [X] T003 [P] [US1] Create failing unit tests in `tests/unit/test_number_models.py` verifying `Service`, `Provider`, and `Numbers` construction and `@validates` enforcement: rejecting empty/whitespace-only `Service.name`, `Provider.name`, `Provider.alias`, `Numbers.phone_number`, and `Numbers.provider_activation_id`; accepting exact non-negative `Decimal` `price` (including `Decimal("0")` and `Decimal("12.3456")`) while rejecting negative `price`, booleans, or non-finite decimals; accepting 3-letter uppercase ISO 4217 `currency` (`"MXN"`, `"USD"`) while rejecting `"mx"`, `"123"`, `"MEXICO"`, or `""`
- [X] T004 [P] [US1] Create failing PostgreSQL integration tests in `tests/integration/test_number_persistence.py` verifying valid `Numbers` persistence for guest and registered `Identity` rows linked to `Service` and `Provider` (preserving exact `NUMERIC(12, 4)` `price`, `currency`, `provider_activation_id`, and server-default `created_at`), FK rejection for non-existent `identity_id`/`service_id`/`provider_id`, and direct-SQL PostgreSQL `CHECK` constraint rejection (`IntegrityError`) for negative `price`, malformed `currency`, and blank `phone_number`/`provider_activation_id`/`name`/`alias`

### Implementation for User Story 1

- [X] T005 [US1] Implement `Service`, `Provider`, and `Numbers` SQLAlchemy 2.x ORM models in `src/app/models/numbers.py` matching `specs/004-numbers/data-model.md` verbatim:
  - `Service` (`__tablename__ = "services"`): `id` (`Uuid(as_uuid=True)`, PK, `default=uuid.uuid4`), `name` (`String(100)`, `nullable=False`, unique `uq_services_name`, `CheckConstraint("btrim(name) <> '' AND name = lower(btrim(name))", name="ck_services_name_normalized")`), `created_at` (`DateTime(timezone=True)`, `nullable=False`, `server_default=func.now()`), `@validates("name")` trimming + lowercasing + rejecting blank strings
  - `Provider` (`__tablename__ = "providers"`): `id` (`Uuid(as_uuid=True)`, PK, `default=uuid.uuid4`), `name` (`String(100)`, `nullable=False`, unique `uq_providers_name`, `CheckConstraint("btrim(name) <> '' AND name = lower(btrim(name))", name="ck_providers_name_normalized")`), `alias` (`String(120)`, `nullable=False`, non-unique, `CheckConstraint("btrim(alias) <> '' AND alias = btrim(alias)", name="ck_providers_alias_non_empty")`), `created_at` (`DateTime(timezone=True)`, `nullable=False`, `server_default=func.now()`), `@validates("name")` trimming + lowercasing + rejecting blank strings, `@validates("alias")` trimming while preserving display casing + rejecting blank strings
  - `Numbers` (`__tablename__ = "numbers"`): `id` (`Uuid(as_uuid=True)`, PK, `default=uuid.uuid4`), `identity_id` (`Uuid(as_uuid=True)`, `ForeignKey("identities.id", ondelete="RESTRICT")`, `nullable=False`), `service_id` (`Uuid(as_uuid=True)`, `ForeignKey("services.id", ondelete="RESTRICT")`, `nullable=False`), `provider_id` (`Uuid(as_uuid=True)`, `ForeignKey("providers.id", ondelete="RESTRICT")`, `nullable=False`), `phone_number` (`String(64)`, `nullable=False`, non-unique, `CheckConstraint("btrim(phone_number) <> ''", name="ck_numbers_phone_non_empty")`), `price` (`Numeric(12, 4)`, `nullable=False`, `CheckConstraint("price >= 0", name="ck_numbers_price_non_negative")`), `currency` (`String(3)`, `nullable=False`, `CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_numbers_currency_iso4217")`), `provider_activation_id` (`String(128)`, `nullable=False`, non-unique, `CheckConstraint("btrim(provider_activation_id) <> ''", name="ck_numbers_activation_id_non_empty")`), `created_at` (`DateTime(timezone=True)`, `nullable=False`, `server_default=func.now()`), non-unique indexes `ix_numbers_identity_created_at` `(identity_id, created_at)`, `ix_numbers_service_id` `(service_id)`, `ix_numbers_provider_id` `(provider_id)`, `ix_numbers_phone_number` `(phone_number)`, `ix_numbers_provider_activation_id` `(provider_activation_id)`, and `@validates` hooks for `phone_number`, `price`, `currency`, and `provider_activation_id`
- [X] T006 [P] [US1] Register `Service`, `Provider`, and `Numbers` metadata imports in `src/app/main.py` (`from app.models import numbers as _numbers_models  # noqa: F401`) and `alembic/env.py` (`from app.models.numbers import Numbers, Provider, Service  # noqa: F401`)
- [X] T007 [US1] Create reversible Alembic migration `alembic/versions/006_replace_purchase_history_with_numbers.py` (`revision = "006_replace_purchase_history_with_numbers"`, `down_revision = "005_add_session_revoked_at"`) that in `upgrade()` drops `identity_purchase_history_entries` (guarded with `sa.inspect(bind).has_table("identity_purchase_history_entries")`) and creates `services`, `providers`, and `numbers` with all PKs, `ON DELETE RESTRICT` FKs, unique constraints (`uq_services_name`, `uq_providers_name`), `CHECK` constraints (`ck_services_name_normalized`, `ck_providers_name_normalized`, `ck_providers_alias_non_empty`, `ck_numbers_phone_non_empty`, `ck_numbers_price_non_negative`, `ck_numbers_currency_iso4217`, `ck_numbers_activation_id_non_empty`), and non-unique indexes (`ix_numbers_identity_created_at`, `ix_numbers_service_id`, `ix_numbers_provider_id`, `ix_numbers_phone_number`, `ix_numbers_provider_activation_id`), and in `downgrade()` drops `numbers`, `providers`, `services` and restores `identity_purchase_history_entries` and `ix_identity_purchase_history_identity_id`

**Checkpoint**: User Story 1 (MVP) is complete and independently verifiable — structured `Numbers` records persist with full ORM and PostgreSQL validation

---

## Phase 4: User Story 2 - Support extensible normalized services and recycled phone numbers (Priority: P1)

**Goal**: Guarantee runtime extensibility of `services` and `providers` with canonical lowercase-trimmed unique `name` normalization, public display `alias` flexibility, verbatim raw provider `phone_number` storage, repeated multi-use recording of recycled phone numbers and overlapping `provider_activation_id` values ordered by `created_at`, and `ON DELETE RESTRICT` referential protection (`FR-001`–`FR-003`, `FR-005`–`FR-008`, `FR-010`)

**Independent Test**: Add arbitrary new `Service` and `Provider` entries dynamically without schema changes; verify `"  Google  "` / `"GOOGLE"` normalize to `"google"` and collide on `uq_services_name` (and same for `Provider.name`); verify two `Provider` rows may share the same `alias` with preserved display casing; record the identical raw non-E.164 `phone_number` across the same identity, different identities, different services, and different providers (including duplicate `provider_activation_id`) ordered by `created_at`; verify deleting a referenced `Identity`, `Service`, or `Provider` fails with `IntegrityError`

### Tests for User Story 2 (write FIRST — confirm FAIL or verify coverage before hardening) ⚠️

- [X] T008 [P] [US2] Add unit tests in `tests/unit/test_number_models.py` verifying `Service.name` and `Provider.name` trim leading/trailing whitespace and convert to lowercase (e.g., `"  YouTube  "` → `"youtube"`, `"  Grizzly_SMS "` → `"grizzly_sms"`), `Provider.alias` trims surrounding whitespace while preserving display casing (`"  Grizzly Primary  "` → `"Grizzly Primary"`), and `Numbers.phone_number` preserves raw provider strings verbatim without trimming or E.164 rewriting (e.g., `"525512345678"`, `"+52 55-1234-5678"`)
- [X] T009 [P] [US2] Add PostgreSQL integration tests in `tests/integration/test_number_persistence.py` covering: (a) dynamic insertion of arbitrary new `Service` (`youtube`, `other`, `tiktok`) and `Provider` rows without migrations; (b) duplicate case/whitespace service and provider names rejected by `uq_services_name` / `uq_providers_name` and unnormalized direct SQL rejected by `ck_services_name_normalized` / `ck_providers_name_normalized`; (c) two distinct `Provider` rows sharing an identical `alias` succeed; (d) identical raw `phone_number` recorded repeatedly across the same identity+service, same identity+different service, different identity+different service, and different provider ordered chronologically by `created_at`; (e) duplicate `provider_activation_id` values allowed across rows; (f) `DELETE` on referenced `identities`, `services`, or `providers` rejected by `ON DELETE RESTRICT` (`IntegrityError`)

### Implementation for User Story 2

- [X] T010 [US2] Verify and refine normalization hooks, verbatim raw phone handling, non-unique indexes, and `ON DELETE RESTRICT` foreign keys in `src/app/models/numbers.py` and `alembic/versions/006_replace_purchase_history_with_numbers.py` until all US2 unit and PostgreSQL integration tests pass

**Checkpoint**: User Stories 1 and 2 both pass independently — reseller persistence semantics (extensible normalized registries, recycled phone numbers, non-unique activation IDs, deletion protection) are fully verified

---

## Phase 5: User Story 3 - Retire obsolete free-text purchase history placeholder cleanly (Priority: P2)

**Goal**: Completely remove `identity_purchase_history_entries`, `IdentityPurchaseHistoryEntry`, `PurchaseHistoryCreate`/`PurchaseHistoryEntry`, `list_purchases`/`add_purchase`, and `GET/POST /me/purchase-history` while exposing zero new HTTP endpoints, preserving `Numbers` rows across `DELETE /session` logout, verifying reversible Alembic migrations, and maintaining exact OpenAPI `0.4.0` contract parity (`FR-011`–`FR-014`, `SC-001`, `SC-004`, `SC-005`)

**Independent Test**: Confirm `GET/POST /me/purchase-history` return `404` and zero new number/service/provider endpoints exist; confirm `tests/integration/test_openapi_parity.py` passes against `openapi.yaml` (`0.4.0`); confirm `DELETE /session` revokes the credential while keeping linked `Numbers` rows intact in PostgreSQL; confirm Alembic `upgrade head` → `downgrade 005_add_session_revoked_at` → `upgrade head` drops and restores `identity_purchase_history_entries` cleanly

### Tests for User Story 3 (write FIRST — confirm FAIL before implementation) ⚠️

- [X] T011 [P] [US3] Update `tests/integration/test_identity_api.py` to remove legacy `GET/POST /me/purchase-history` test flows, retain checkout-state/registration/suspension coverage (checking `GET /me/checkout-state` returns `403` for suspended identities), and assert `GET /me/purchase-history` and `POST /me/purchase-history` return `404`
- [X] T012 [P] [US3] Update `tests/integration/test_session_logout_api.py` to remove legacy `GET/POST /me/purchase-history` and `identity_repo.list_purchases` assertions and instead insert `Service`, `Provider`, and `Numbers` rows linked to the identity before `DELETE /session`, asserting those `Numbers` rows remain intact in PostgreSQL after logout (`FR-011`)
- [X] T013 [P] [US3] Update `tests/integration/test_openapi_parity.py` to verify live `app.openapi()` matches repository-root `openapi.yaml` (version `0.4.0`), explicitly assert `/me/purchase-history` is absent from paths, `PurchaseHistoryEntry`/`PurchaseHistoryCreate` are absent from schemas, and zero `/numbers`, `/services`, or `/providers` routes are exposed (`FR-013`, `FR-014`)
- [X] T014 [P] [US3] Add an Alembic migration round-trip integration test in `tests/integration/test_number_persistence.py` exercising `upgrade head` → verify `services`, `providers`, `numbers` exist and `identity_purchase_history_entries` is absent → `downgrade 005_add_session_revoked_at` → verify `identity_purchase_history_entries` is restored and `numbers`/`providers`/`services` are absent → `upgrade head` against PostgreSQL 18.7 (`SC-004`)

### Implementation for User Story 3

- [X] T015 [P] [US3] Remove `IdentityPurchaseHistoryEntry` from `src/app/models/identity.py` and remove its import from `alembic/env.py`
- [X] T016 [P] [US3] Remove `PurchaseHistoryCreate` and `PurchaseHistoryEntry` from `src/app/schemas/identity.py`
- [X] T017 [P] [US3] Remove `list_purchases` and `add_purchase` (and `IdentityPurchaseHistoryEntry` import) from `src/app/repositories/protocols.py` and `src/app/repositories/identity_repository.py`
- [X] T018 [US3] Remove `list_purchases` and `add_purchase` (and `IdentityPurchaseHistoryEntry` import) from `src/app/services/identity_service.py` and remove `GET /me/purchase-history`, `POST /me/purchase-history`, and unused `PurchaseHistoryCreate`/`PurchaseHistoryEntry`/`status` imports from `src/app/api/routes/me.py`
- [X] T019 [US3] Sync `specs/004-numbers/contracts/openapi.yaml` into repository-root `openapi.yaml` (removing `/me/purchase-history`, `PurchaseHistoryEntry`, `PurchaseHistoryCreate`, and bumping `info.version` to `0.4.0`) and bump `app = FastAPI(title="QuieroUnSMS Backend", version="0.4.0")` in `src/app/main.py`

**Checkpoint**: All three user stories pass independently — legacy placeholder is completely retired, zero new HTTP endpoints are exposed, logout preserves `Numbers`, and OpenAPI `0.4.0` parity is green

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Full end-to-end validation, residual reference audit, and quickstart acceptance proof

- [X] T020 Run the full Pytest suite (`.venv/bin/pytest tests/unit/ tests/integration/`) and Alembic CLI round-trip (`.venv/bin/alembic upgrade head` → `.venv/bin/alembic downgrade 005_add_session_revoked_at` → `.venv/bin/alembic upgrade head`) per `specs/004-numbers/quickstart.md`
- [X] T021 Audit repository for any lingering references to `IdentityPurchaseHistoryEntry`, `identity_purchase_history_entries`, `PurchaseHistoryCreate`, `PurchaseHistoryEntry`, `list_purchases`, `add_purchase`, or `/me/purchase-history` across `src/`, `tests/`, and `openapi.yaml` (excluding historical Alembic revisions `002` and `006` downgrade), and confirm `SC-001`–`SC-005` and the Number Lifecycle & Account Compliance Checklist in `specs/004-numbers/plan.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately (`T001`)
- **Foundational (Phase 2)**: Depends on Phase 1 (`T001`) — confirms test DB harness (`T002`)
- **User Story 1 (Phase 3 — P1 MVP)**: Depends on Phase 2 (`T002`) — tests `T003` & `T004` in parallel → `T005` → `T006` & `T007`
- **User Story 2 (Phase 4 — P1)**: Depends on Phase 3 (`T005`–`T007`) — tests `T008` & `T009` in parallel → `T010`
- **User Story 3 (Phase 5 — P2)**: Depends on Phase 3 (`T005`–`T007`, since `T012` persists `Numbers` rows across logout and `T014` tests migration `006`) — tests `T011`–`T014` in parallel → implementation `T015`–`T017` in parallel → `T018` & `T019`
- **Polish (Phase 6)**: Depends on Phases 3–5 (`T001`–`T019`)

### User Story Dependencies

- **US1 (P1)**: Standalone MVP delivering `Service`, `Provider`, and `Numbers` models, constraints, and migration `006`
- **US2 (P1)**: Extends US1 verification to canonical normalization, non-unique provider aliases, recycled raw phone numbers, non-unique activation IDs, and `ON DELETE RESTRICT`
- **US3 (P2)**: Can run after US1 (`T005`–`T007`) in parallel with US2 if coordinating edits to `tests/integration/test_number_persistence.py`, delivering complete placeholder retirement and OpenAPI `0.4.0` parity

### Within Each User Story

- Tests MUST be written FIRST and confirmed failing (Red) before implementing or modifying production code (Green)
- Models (`src/app/models/numbers.py`) before metadata registration (`src/app/main.py`, `alembic/env.py`) and migration (`alembic/versions/006_replace_purchase_history_with_numbers.py`)
- Placeholder removal in models/schemas/repositories (`T015`–`T017`) before service/routes (`T018`) and OpenAPI/version sync (`T019`)

### Parallel Opportunities

- **Phase 3 (US1)**: `T003` (`tests/unit/test_number_models.py`) and `T004` (`tests/integration/test_number_persistence.py`) can be written in parallel; `T006` (`src/app/main.py`, `alembic/env.py`) and `T007` (`alembic/versions/006_replace_purchase_history_with_numbers.py`) can be written in parallel after `T005`
- **Phase 4 (US2)**: `T008` (`tests/unit/test_number_models.py`) and `T009` (`tests/integration/test_number_persistence.py`) can be written in parallel
- **Phase 5 (US3)**: `T011`, `T012`, `T013`, and `T014` edit four separate test files and can run in parallel; `T015`, `T016`, and `T017` edit separate source files and can run in parallel

---

## Parallel Example: User Story 1

```bash
# Write failing unit and integration tests for US1 in parallel (different files):
Task T003: "Create failing unit tests for Service, Provider, and Numbers validation in tests/unit/test_number_models.py"
Task T004: "Create failing PostgreSQL integration tests for persistence, FKs, and CHECK constraints in tests/integration/test_number_persistence.py"
```

---

## Parallel Example: User Story 3

```bash
# Update/add US3 failing tests in parallel (4 separate files):
Task T011: "Update tests/integration/test_identity_api.py to remove /me/purchase-history flows and assert 404"
Task T012: "Update tests/integration/test_session_logout_api.py to assert logout preserves Numbers rows"
Task T013: "Update tests/integration/test_openapi_parity.py to assert OpenAPI 0.4.0 parity and zero new routes"
Task T014: "Add Alembic 006 upgrade/downgrade/upgrade round-trip test in tests/integration/test_number_persistence.py"

# Retire placeholder across models, schemas, and repositories in parallel (different files):
Task T015: "Remove IdentityPurchaseHistoryEntry from src/app/models/identity.py and alembic/env.py"
Task T016: "Remove PurchaseHistoryCreate and PurchaseHistoryEntry from src/app/schemas/identity.py"
Task T017: "Remove list_purchases and add_purchase from src/app/repositories/protocols.py and src/app/repositories/identity_repository.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2 — both P1)

1. Complete Phase 1: Setup (`T001`)
2. Complete Phase 2: Foundational (`T002`)
3. Complete Phase 3: User Story 1 (`T003`–`T007`) — core `Service`, `Provider`, `Numbers` persistence & migration `006`
4. Complete Phase 4: User Story 2 (`T008`–`T010`) — verified normalization, multi-use recycling, non-unique activation IDs, `ON DELETE RESTRICT`
5. **STOP and VALIDATE**: Run `tests/unit/test_number_models.py` and `tests/integration/test_number_persistence.py`

### Incremental Delivery

1. Setup + Foundational (`T001`–`T002`) → Baseline verified
2. User Story 1 (`T003`–`T007`) → Core `services`, `providers`, `numbers` models + migration `006` (MVP!)
3. User Story 2 (`T008`–`T010`) → Full reseller semantics verified (normalization, recycling, `ON DELETE RESTRICT`)
4. User Story 3 (`T011`–`T019`) → Clean retirement of `identity_purchase_history_entries` & `/me/purchase-history`, OpenAPI `0.4.0` parity
5. Polish (`T020`–`T021`) → Full suite, CLI Alembic round-trip, zero residual references, compliance check

---

## Notes

- Strict TDD per Constitution Principle I: write/update tests first, confirm failure (Red), implement minimal passing code (Green), then refactor
- Expose **zero new HTTP API endpoints** (`FR-013`, `SC-005`)
- Preserve raw provider `phone_number` strings verbatim — do **not** trim or coerce to E.164 (`FR-005`)
- Keep `phone_number`, `provider_activation_id`, and `providers.alias` **non-unique**; enforce uniqueness only on normalized `services.name` (`uq_services_name`) and `providers.name` (`uq_providers_name`)
- Preserve `numbers` rows indefinitely in v1 and across `DELETE /session` logout (`FR-008`, `FR-011`)


---

## Phase 7: Convergence

- [X] T022 Update `tests/integration/test_number_persistence.py` so chronological `ORDER BY created_at` is verified across distinct timestamps (including out-of-order insertion) and assert `Service.created_at` and `Provider.created_at` are populated per FR-010, US2/AC3, FR-003 (partial)
- [X] T023 Extend `tests/integration/test_number_persistence.py` to assert Alembic migration `006` creates all expected indexes, unique constraints, and `ON DELETE RESTRICT` foreign keys, add direct-SQL `CHECK` assertions for untrimmed `services.name` and `providers.alias`, and wrap expected `IntegrityError` checks in `db_session.begin_nested()` savepoints to eliminate `SAWarning` rollback warnings per SC-004, data-model.md (partial)
- [X] T024 Align the docstring `Revision ID` in `alembic/versions/006_replace_purchase_history_with_numbers.py` with `revision = "006_add_numbers_tables"` per plan: Alembic migration 006 (partial)


---

## Phase 8: Provider Design Update (2026-12-17)

- [X] T025 Replace database `Provider` (`providers` table) with codebase-defined `SmsProvider` (`GRIZZLY_SMS = "grizzly_sms"`, `display_name = "GrizzlySMS"`) in `src/app/models/numbers.py`, replace `numbers.provider_id` FK with normalized `numbers.provider` column (`ck_numbers_provider_normalized`, `ix_numbers_provider`), and update `alembic/env.py` and `alembic/versions/006_replace_purchase_history_with_numbers.py` per FR-003, FR-004, FR-008
- [X] T026 Add `GRIZZLY_SMS_API_KEY` environment-variable setting and `Settings.get_provider_api_key(SmsProvider)` in `src/app/core/config.py`, document `GRIZZLY_SMS_API_KEY=` in `.env.example`, and update unit/integration tests (`tests/unit/test_number_models.py`, `tests/integration/test_number_persistence.py`, `tests/integration/test_session_logout_api.py`) per FR-003
- [X] T027 Sync `specs/004-numbers/spec.md`, `data-model.md`, `plan.md`, `research.md`, and `quickstart.md` with codebase-defined `SmsProvider` and environment-variable provider API keys
