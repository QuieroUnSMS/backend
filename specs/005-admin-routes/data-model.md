# Data Model: Token-Protected Admin Routes

**Feature**: `005-admin-routes`  
**Date**: 2026-12-17  
**Spec**: [spec.md](./spec.md)

## Persistence Impact

**No database schema changes or Alembic migrations are required for this feature.**

The administrative access token is a single static operator-configured secret loaded from runtime environment configuration (`.env` / process environment variables) via `pydantic-settings`. No tables are created, altered, or dropped, and existing entities (`identities`, `session_credentials`, `identity_checkout_states`, `services`, `providers`, `numbers`) remain untouched.

## Conceptual & Runtime Models

### 1. Application Settings (`Settings` in `src/app/core/config.py`)

Extends the existing Pydantic `BaseSettings` model (configured with `env_file=".env"`, `extra="ignore"`):

| Field | Type | Env Variable | Default | Validation / Behavior |
|-------|------|--------------|---------|-----------------------|
| `database_url` *(existing)* | `str` | `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/quierounsms_dev` | Unchanged |
| `admin_token` *(new)* | `SecretStr \| None` | `ADMIN_TOKEN` | `None` | Masked in `repr`/`str`; `None`, empty (`""`), or whitespace-only values trigger fail-closed denial on all `/admin/*` routes |

**Environment template (`.env.example`)**:
- Documents `ADMIN_TOKEN=` alongside `DATABASE_URL=...` with a comment instructing operators to set a strong secret in their local/deployment `.env` file (which is gitignored) and never commit real tokens.

### 2. Administrative Status Payload (`AdminStatusRead` in `src/app/schemas/admin.py`)

Pydantic response schema returned by `GET /admin/status` when authorized:

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| `status` | `Literal["ok"]` | Yes | Always `"ok"` | Confirms authorized administrative access and operational readiness of the admin surface |

### 3. Error Payload (`ErrorDetail`, existing in `openapi.yaml`)

Returned on all unauthorized requests to `/admin/*` with HTTP `401 Unauthorized`:

| Field | Type | Value | Description |
|-------|------|-------|-------------|
| `detail` | `str` | `"Token de administrador no válido o ausente"` | Uniform Spanish authorization error; never echoes submitted or configured token values |

## Validation Rules & Invariants

1. **Fail-closed configuration check**: If `settings.admin_token` is `None`, or `settings.admin_token.get_secret_value().strip() == ""`, every request to `/admin/*` MUST be rejected with `InvalidAdminTokenError` (`401`).
2. **Bearer scheme & non-blank presented token**: If the `Authorization` header is missing, does not use the `Bearer` scheme (e.g., `Basic` or missing scheme), or has an empty/whitespace-only bearer credential, the request MUST be rejected with `InvalidAdminTokenError` (`401`).
3. **Exact, constant-time match**: Presented bearer credential and configured raw token string are compared byte-for-byte in constant time via `secrets.compare_digest` without trimming or case-folding; any mismatch (including extra whitespace, altered casing, or partial prefix) MUST raise `InvalidAdminTokenError` (`401`).
4. **Cross-credential isolation**:
   - Customer session credentials (`Authorization: Bearer <session_token>`) are never accepted by `require_admin_token` (admin auth validates solely against `Settings.admin_token`).
   - The `ADMIN_TOKEN` (`Authorization: Bearer <admin_token>`) is never accepted by customer session resolution (`get_current_identity` / `SessionService.resolve`, which validates solely against hashed `session_credentials`).
5. **Zero secret exposure & no attempt logging**: Raw token values MUST NOT appear in exception messages, HTTP responses, OpenAPI examples, or logs; administrative access attempts are not audit-logged.
