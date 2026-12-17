# Data Model: Provider-Supplied Number Usage Persistence

**Feature**: `004-numbers` | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

## Entity: Service (`services`)

Extensible registry of canonical target verification services (e.g., `google`, `facebook`, `youtube`, `other`).

| Field (logical) | Column | PostgreSQL Type | Constraints & Rules |
|-----------------|--------|-----------------|---------------------|
| Identifier | `id` | `UUID` | PK; generated via `uuid.uuid4` in ORM |
| Canonical name | `name` | `VARCHAR(100)` | `NOT NULL`; `UNIQUE` (`uq_services_name`); `CHECK (btrim(name) <> '' AND name = lower(btrim(name)))` (`ck_services_name_normalized`) |
| Created at | `created_at` | `TIMESTAMPTZ` | `NOT NULL`; `DEFAULT now()` |

**ORM validation (`Service`)**:
- `@validates("name")`: strips leading/trailing whitespace and converts to lowercase; raises `ValueError` if empty or whitespace-only.

**Invariants**:
- Service names are flat (no category hierarchy in v1) and extensible at runtime without schema migrations (`FR-001`, `FR-002`).
- Two names differing only in casing or surrounding whitespace (e.g., `"  Google  "` and `"google"`) normalize to the same canonical value and cannot both exist.
- Retained indefinitely in v1; cannot be deleted while referenced by any `numbers` row (`FR-008`, `FR-011`).

---

## Codebase-Defined: SmsProvider (`src/app/models/numbers.py`) & Provider API Keys (`src/app/core/config.py`)

External SMS providers are defined in the codebase (not in a database table), with their API keys supplied via environment variables:
- `SmsProvider.GRIZZLY_SMS` — canonical value `"grizzly_sms"`, display name `"GrizzlySMS"`, API key from `GRIZZLY_SMS_API_KEY` (`Settings.grizzly_sms_api_key` / `Settings.get_provider_api_key(SmsProvider.GRIZZLY_SMS)`).

---

## Entity: Numbers (`numbers`)

Append-only record of a single instance where a user used a provider-supplied temporary phone number for a target service. Replaces the retired `identity_purchase_history_entries` table.

| Field (logical) | Column | PostgreSQL Type | Constraints & Rules |
|-----------------|--------|-----------------|---------------------|
| Identifier | `id` | `UUID` | PK; generated via `uuid.uuid4` in ORM |
| Owning user identity | `identity_id` | `UUID` | `NOT NULL`; FK → `identities.id` `ON DELETE RESTRICT` |
| Target service | `service_id` | `UUID` | `NOT NULL`; FK → `services.id` `ON DELETE RESTRICT` |
| External SMS provider | `provider` | `VARCHAR(100)` | `NOT NULL`; non-unique; codebase-defined provider value (e.g., `"grizzly_sms"`); `CHECK (btrim(provider) <> '' AND provider = lower(btrim(provider)))` (`ck_numbers_provider_normalized`) |
| Raw phone number | `phone_number` | `VARCHAR(64)` | `NOT NULL`; non-unique; stored verbatim; `CHECK (btrim(phone_number) <> '')` (`ck_numbers_phone_non_empty`) |
| Price | `price` | `NUMERIC(12, 4)` | `NOT NULL`; exact decimal; `CHECK (price >= 0)` (`ck_numbers_price_non_negative`) |
| Currency code | `currency` | `VARCHAR(3)` | `NOT NULL`; ISO 4217 uppercase; `CHECK (currency ~ '^[A-Z]{3}$')` (`ck_numbers_currency_iso4217`) |
| Provider activation ID | `provider_activation_id` | `VARCHAR(128)` | `NOT NULL`; non-unique; `CHECK (btrim(provider_activation_id) <> '')` (`ck_numbers_activation_id_non_empty`) |
| Created at | `created_at` | `TIMESTAMPTZ` | `NOT NULL`; `DEFAULT now()` |

**ORM validation (`Numbers`)**:
- `@validates("provider")`: trims whitespace, lowercases, and validates against `SmsProvider` (rejecting blank or unsupported providers with `ValueError`) (`FR-003`, `FR-004`).
- `@validates("phone_number")`: rejects empty or whitespace-only strings (`ValueError`); preserves the exact raw provider string verbatim without trimming or E.164 rewriting (`FR-005`).
- `@validates("price")`: converts/validates exact `Decimal` (rejecting booleans, non-finite values, or `< 0`; allows `Decimal("0")`) (`FR-009`).
- `@validates("currency")`: rejects non-strings or values not matching `^[A-Z]{3}$` (no silent case coercion) (`FR-009`).
- `@validates("provider_activation_id")`: rejects empty or whitespace-only strings (`ValueError`) (`FR-004`, `FR-007`).

**Invariants**:
- No uniqueness constraint on `phone_number`: the same phone number may appear arbitrarily many times for the same user, different users, the same service, or different services (`FR-006`).
- No uniqueness constraint on `provider`, `provider_activation_id`, or `(provider, provider_activation_id)` (`FR-007`).
- Append-only under v1 indefinite retention; preserved when any session credential for `identity_id` is revoked/logged out (`FR-011`).

---

## Retired Entity: IdentityPurchaseHistoryEntry (`identity_purchase_history_entries`)

- Dropped in Alembic migration `006_replace_purchase_history_with_numbers.py` (clean pre-launch destructive drop; recreated in `downgrade()` for reversibility).
- Removed from `src/app/models/identity.py`, `alembic/env.py`, `src/app/schemas/identity.py`, `src/app/repositories/protocols.py`, `src/app/repositories/identity_repository.py`, `src/app/services/identity_service.py`, `src/app/api/routes/me.py`, and root `openapi.yaml`.

---

## Indexes

| Table | Index Name | Columns | Unique | Purpose |
|-------|------------|---------|--------|---------|
| `services` | `uq_services_name` | `(name)` | Yes | Enforce canonical service uniqueness & fast lookup by name |
| `numbers` | `ix_numbers_identity_created_at` | `(identity_id, created_at)` | No | Chronological per-identity usage history & FK delete check |
| `numbers` | `ix_numbers_service_id` | `(service_id)` | No | Service-filtered queries & FK delete check |
| `numbers` | `ix_numbers_provider` | `(provider)` | No | Provider-filtered queries |
| `numbers` | `ix_numbers_phone_number` | `(phone_number)` | No | Chronological lookup of repeated usages of recycled numbers |
| `numbers` | `ix_numbers_provider_activation_id` | `(provider_activation_id)` | No | Lookup by external provider activation reference |

---

## Relationships

```text
Identity 1 ──── * Numbers * ──── 1 Service
```

- `Identity 1 --- * SessionCredential` *(unchanged)*
- `Identity 1 --- 0..1 IdentityCheckoutState` *(unchanged)*
- `Identity 1 --- * Numbers` *(replaces `IdentityPurchaseHistoryEntry`; `ON DELETE RESTRICT`)*
- `Service 1 --- * Numbers` *(`ON DELETE RESTRICT`)*

---

## Mapping to Layers

| Layer | Artifact | Scope in `004-numbers` |
|-------|----------|------------------------|
| Migration | `alembic/versions/006_replace_purchase_history_with_numbers.py` | Drop `identity_purchase_history_entries`; create `services` and `numbers` (revision `006_add_numbers_tables`, reversible) |
| ORM | `src/app/models/numbers.py` | `SmsProvider` enum + `Service` and `Numbers` SQLAlchemy models + `@validates` hooks |
| Config | `src/app/core/config.py`, `.env.example` | `GRIZZLY_SMS_API_KEY` env var in `Settings` + `get_provider_api_key(SmsProvider)` |
| ORM / Metadata | `src/app/models/identity.py`, `alembic/env.py`, `src/app/main.py` | Remove `IdentityPurchaseHistoryEntry`; register `Service` and `Numbers` on `Base.metadata` |
| API / Service / Repo | `src/app/api/routes/me.py`, `src/app/schemas/identity.py`, `src/app/services/identity_service.py`, `src/app/repositories/*`, `openapi.yaml` | Remove obsolete placeholder `/me/purchase-history` routes, schemas, methods, and OpenAPI paths; expose zero new endpoints |
