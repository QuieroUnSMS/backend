# Research & Technical Decisions: Provider-Supplied Number Usage Persistence

**Feature**: `004-numbers` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

## Decision 1: Three-Table Relational Model (`services`, `providers`, `numbers`)

- **Decision**: Model persistence using three dedicated tables in a new ORM module `src/app/models/numbers.py`:
  1. `services` (`Service`) — extensible registry of canonical verification service names (`google`, `facebook`, `youtube`, `other`, etc.).
  2. `providers` (`Provider`) — extensible registry of external SMS providers with unique canonical `name` and public-facing display `alias`.
  3. `numbers` (`Numbers`) — append-only usage events linking `identities.id`, `services.id`, and `providers.id` alongside `phone_number`, `price`, `currency`, `provider_activation_id`, and `created_at`.
- **Rationale**:
  - Matches the approved Concept Option B plus the explicit specification clarifications (`providers` table with unique canonical `name` and public display `alias`).
  - Separates canonical lookup registries from append-only usage events so new services and providers can be added dynamically without migrations or closed PostgreSQL `ENUM` types, while keeping repeated usages of recycled phone numbers naturally multi-row and chronologically ordered.
  - Renders cleanly in the project's SchemaSpy / `erd-ui` workflow (`docker-compose.yml`).
- **Alternatives considered**:
  - Single flat `numbers` table storing `service` and `provider` as raw text columns: rejected because it cannot enforce canonical service/provider deduplication or house the public provider `alias`.
  - PostgreSQL `ENUM` types for services/providers: rejected because `FR-001` and `FR-003` require runtime extensibility without schema migrations.

## Decision 2: Dual-Layer Normalization and Database Constraints

- **Decision**: Enforce normalization and domain invariants at **both** the SQLAlchemy ORM layer (`@validates` hooks) and PostgreSQL 18.7 table `CHECK` / `UNIQUE` constraints:
  - `services.name` and `providers.name`: ORM trims whitespace, lowercases, and rejects blank values (`ValueError`); PostgreSQL enforces `CHECK (btrim(name) <> '' AND name = lower(btrim(name)))` and `UNIQUE (name)`.
  - `providers.alias`: ORM trims surrounding whitespace (preserving display casing) and rejects blank values; PostgreSQL enforces `CHECK (btrim(alias) <> '' AND alias = btrim(alias))`. Not forced unique so internal provider names remain decoupled from public display labels.
  - `numbers.phone_number`: Preserved verbatim as the raw provider string (no trimming or E.164 rewriting); ORM and PostgreSQL (`CHECK (btrim(phone_number) <> '')`) reject empty or whitespace-only values.
  - `numbers.provider_activation_id`: Preserved as an opaque non-empty string, **non-unique**; ORM and PostgreSQL (`CHECK (btrim(provider_activation_id) <> '')`) reject blank values.
  - `numbers.price`: Stored as `NUMERIC(12, 4)` (`Decimal` in Python) with `CHECK (price >= 0)` and ORM validation rejecting negative values or NaN/Infinity while allowing `0`.
  - `numbers.currency`: Stored as `VARCHAR(3)` with PostgreSQL regex constraint `CHECK (currency ~ '^[A-Z]{3}$')` and ORM validation rejecting non-ISO-4217 3-letter uppercase alphabetic strings.
- **Rationale**:
  - Because this slice delivers schema + Alembic migration + SQLAlchemy models without HTTP endpoints or application services, enforcing invariants at both ORM and PostgreSQL levels guarantees invalid data is rejected whether written through SQLAlchemy models or directly via SQL.
  - `NUMERIC(12, 4)` provides exact arbitrary-precision decimal arithmetic (avoiding IEEE-754 floating-point drift) and comfortably supports fractional-cent wholesale/retail SMS provider pricing (e.g., `0.0850 USD` or `15.5000 MXN`) up to `99,999,999.9999`.
- **Alternatives considered**:
  - Integer minor units (cents): rejected because SMS provider prices frequently include sub-cent precision (3–4 decimal places in USD) and the spec explicitly calls for exact non-negative decimal amounts.
  - Application-only validation without PostgreSQL `CHECK` constraints: rejected because direct database writes or future raw queries could violate canonical naming or price/currency invariants.
  - `CITEXT` extension for `name`: rejected to avoid introducing PostgreSQL extension dependencies when canonical lowercase storage + standard `UNIQUE` + `CHECK (name = lower(btrim(name)))` works natively and indexes cleanly in PostgreSQL 18.7.

## Decision 3: Referential Integrity & Indexing Strategy

- **Decision**:
  - Use `UUID` primary keys (`Uuid(as_uuid=True)`, `default=uuid.uuid4`) and `TIMESTAMPTZ` `created_at` (`server_default=func.now()`) across all three tables, matching `src/app/models/identity.py`.
  - Apply `ON DELETE RESTRICT` on all three foreign keys in `numbers` (`identity_id → identities.id`, `service_id → services.id`, `provider_id → providers.id`).
  - Create non-unique B-tree indexes on:
    - `numbers (identity_id, created_at)` — chronological history queries per user.
    - `numbers (service_id)` — FK lookup and service-based reporting.
    - `numbers (provider_id)` — FK lookup and provider-based reporting.
    - `numbers (phone_number)` — chronological lookups across recycled usages of the same number.
    - `numbers (provider_activation_id)` — fast lookup by external provider activation ID when SMS webhooks/polling arrive later.
- **Rationale**:
  - `ON DELETE RESTRICT` satisfies `FR-008` and matches the exact FK convention already established on `session_credentials`, `identity_checkout_states`, and the retired `identity_purchase_history_entries`.
  - Indexing FK columns and `phone_number`/`provider_activation_id` ensures referential delete checks and future MVP lookup queries remain fast without enforcing unwanted uniqueness.
- **Alternatives considered**:
  - `ON DELETE CASCADE`: rejected because `FR-008` and `FR-011` require preventing deletion of referenced identities/services/providers under indefinite v1 retention.
  - Composite unique constraint on `(provider_id, provider_activation_id)`: rejected because the product owner explicitly confirmed keeping `provider_activation_id` non-unique.

## Decision 4: Retiring `identity_purchase_history_entries` and `/me/purchase-history`

- **Decision**:
  - In Alembic migration `006_replace_purchase_history_with_numbers.py` (revising `005_add_session_revoked_at`), drop `identity_purchase_history_entries` (guarded with `has_table` in `upgrade()`, recreated cleanly in `downgrade()`) and create `services`, `providers`, and `numbers`.
  - Remove `IdentityPurchaseHistoryEntry` from `src/app/models/identity.py` and `alembic/env.py` (registering `Service`, `Provider`, `Numbers` in `alembic/env.py` and `src/app/main.py`).
  - Remove obsolete placeholder code:
    - `PurchaseHistoryCreate` and `PurchaseHistoryEntry` from `src/app/schemas/identity.py`.
    - `GET /me/purchase-history` and `POST /me/purchase-history` from `src/app/api/routes/me.py`.
    - `list_purchases` and `add_purchase` from `IdentityService`, `IdentityRepositoryProtocol`, and `SqlAlchemyIdentityRepository`.
    - `/me/purchase-history` path and `PurchaseHistoryEntry`/`PurchaseHistoryCreate` schemas from root `openapi.yaml`, bumping API version `0.3.0` → `0.4.0` in both `openapi.yaml` and `src/app/main.py`.
  - Update existing integration tests (`tests/integration/test_identity_api.py`, `tests/integration/test_session_logout_api.py`, `tests/integration/test_openapi_parity.py`) to reflect removal of `/me/purchase-history` and verify that logout preserves recorded `Numbers` rows in PostgreSQL (`FR-011`).
- **Rationale**:
  - Directly satisfies `FR-012`, `FR-013`, `FR-014`, and Constitution Principle VI (OpenAPI Contract Parity verified by `tests/integration/test_openapi_parity.py`).
  - Pre-launch destructive drop is explicitly approved (`spec.md` Assumptions); recreating the dropped table in `downgrade()` preserves full migration reversibility (`SC-004`).
- **Alternatives considered**:
  - Leaving `GET/POST /me/purchase-history` stubbed or returning `501`: rejected because product decision explicitly requires removing the obsolete placeholder endpoints and exposing zero new HTTP endpoints.

## Decision 5: Persistence-Only Slice Alignment with Layered Architecture

- **Decision**: Deliver only SQLAlchemy ORM models (`src/app/models/numbers.py`), Alembic migration (`alembic/versions/006_replace_purchase_history_with_numbers.py`), placeholder retirement across existing identity layers/OpenAPI, and thorough unit + PostgreSQL integration + migration tests — without adding speculative `NumbersRepository`, `NumbersService`, or HTTP routes.
- **Rationale**:
  - Explicitly requested by the product owner ("Only database schema, alembic migration and SQLAlchemy model, don't expose any HTTP API endpoints") and specified in `FR-013` / `SC-005`.
  - Does not violate Constitution Principle II: no route or service bypasses repositories (no new routes/services are added), and upcoming SMS provider / purchase features will introduce dedicated repositories and services over `Service`, `Provider`, and `Numbers`.
- **Alternatives considered**:
  - Adding an unused `NumbersRepository`: rejected as speculative code without a calling use case (risking dead code ahead of provider integration).
