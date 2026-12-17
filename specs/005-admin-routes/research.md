# Phase 0 Research: Token-Protected Admin Routes

**Feature**: `005-admin-routes`  
**Date**: 2026-12-17  
**Spec**: [spec.md](./spec.md)

## Research Decisions

### 1. HTTP Credential Transport & OpenAPI Security Scheme

- **Decision**: Transmit the administrative access token via the standard `Authorization: Bearer <admin_token>` HTTP request header using FastAPI's `HTTPBearer(bearerFormat="opaque", scheme_name="adminBearerAuth", auto_error=False)`, documented in OpenAPI as a dedicated `http` bearer security scheme (`adminBearerAuth`).
- **Rationale**:
  - Uses standard HTTP Bearer authentication (`Authorization: Bearer <token>`), avoiding custom headers and aligning with standard tooling, proxies, and existing API conventions.
  - Giving the admin scheme its own OpenAPI `scheme_name="adminBearerAuth"` alongside customer `bearerAuth` makes it explicit in `openapi.yaml` and `/docs` Swagger UI that `/admin/*` requires the administrative token rather than a customer session token, while allowing operators to authorize `adminBearerAuth` independently in `/docs`.
  - Setting `auto_error=False` allows `require_admin_token` + `AdminAuthService` + the `InvalidAdminTokenError` exception handler to return a uniform `401 Unauthorized` JSON response in Spanish (`{"detail": "Token de administrador no válido o ausente"}`) for missing headers, non-Bearer schemes (e.g., `Basic`), blank tokens, invalid/retired tokens, customer session tokens, and unconfigured server tokens rather than FastAPI's default English `403 Not authenticated`.
  - Strict credential isolation is enforced by completely separate validation backends: `/admin/*` validates exclusively against `Settings.admin_token` (never querying `session_credentials`), while customer routes validate exclusively against hashed `session_credentials` (never consulting `Settings.admin_token`).
- **Alternatives considered**:
  - Custom header (`X-Admin-Token` / `APIKeyHeader`): Rejected per user preference for standard `Authorization: Bearer`.
  - Reusing the customer `bearerAuth` OpenAPI security scheme name on `/admin/*`: Confuses `/docs` users into supplying customer session tokens for admin routes; using a distinct `adminBearerAuth` scheme preserves standard `Authorization: Bearer` transport while clearly documenting the privilege boundary.
  - Query parameter (`?token=...`): Rejected because URLs leak secrets into access logs, browser histories, and reverse-proxy logs (violating FR-006 / SC-005).

### 2. Token Configuration via `.env` and Secret Handling

- **Decision**: Define `ADMIN_TOKEN` in `.env` (documented in repository root `.env.example` as an empty/placeholder entry with instructions) and bind it to `Settings.admin_token: SecretStr | None = None` in `src/app/core/config.py` using `pydantic-settings`.
- **Rationale**:
  - `src/app/core/config.py` already uses `pydantic_settings.BaseSettings` with `SettingsConfigDict(env_file=".env", extra="ignore")`, and `.env` is already excluded in `.gitignore`.
  - Typing `admin_token` as Pydantic's `SecretStr | None = None` ensures that:
    - Omitting `ADMIN_TOKEN` from `.env` or process environment does not crash non-admin routes at startup, while failing closed on all `/admin/*` requests (FR-005, SC-003).
    - `repr(settings)`, `str(settings)`, and traceback formatting automatically mask the value (`SecretStr('**********')`), preventing accidental secret leakage (FR-006, SC-005).
  - Updating `.env.example` ensures developers and operators see `ADMIN_TOKEN` alongside `DATABASE_URL` without ever committing a live secret.
  - Providing a thin `get_app_settings()` FastAPI dependency wrapping `get_settings()` enables clean, deterministic dependency overrides in integration tests as well as environment-variable / `.env` reload tests (`get_settings.cache_clear()`).
- **Alternatives considered**:
  - Plain `str | None = None` on `Settings`: Easier to accidentally print or serialize in diagnostics/tracebacks.
  - Required non-optional `admin_token: SecretStr` at startup: Would prevent local runs or existing non-admin tests from booting when `ADMIN_TOKEN` is unset, instead of cleanly failing closed on admin routes as specified by FR-005 / SC-003.
  - Reading `os.environ` directly inside route handlers: Violates Constitution Technical Constraints ("Pydantic models MUST be used for request/response schemas and application settings").

### 3. Constant-Time Secret Comparison & Validation Rules

- **Decision**: Implement `verify_constant_time_token(presented: str, expected: str) -> bool` in `src/app/core/security.py` using `secrets.compare_digest(presented.encode("utf-8"), expected.encode("utf-8"))`, invoked by `AdminAuthService` in `src/app/services/admin_auth_service.py`.
- **Rationale**:
  - `secrets.compare_digest` is part of Python's standard library (zero new dependencies), executes in constant time to resist timing side-channels (FR-006), and handles arbitrary UTF-8 strings safely when UTF-8 encoded.
  - Before calling `compare_digest`, `AdminAuthService.verify_token()` checks fail-closed conditions:
    1. Configured token is `None`, empty (`""`), or whitespace-only (`configured.strip() == ""`) → raise `InvalidAdminTokenError`.
    2. Presented token is `None`, empty (`""`), or whitespace-only (`presented.strip() == ""`) → raise `InvalidAdminTokenError`.
    3. Exact match without trimming or case-folding (`verify_constant_time_token(presented, configured)`) → if `False`, raise `InvalidAdminTokenError`.
  - No access-attempt audit logging is performed (per user requirement and updated spec Assumptions).
- **Alternatives considered**:
  - Standard equality (`presented == expected`): Vulnerable to timing attacks; violates FR-006.
  - Trimming whitespace on presented/configured tokens before comparing: Violates the Edge Cases requirement that tokens with extra leading/trailing whitespace must be rejected.

### 4. Namespace-Wide Router Enforcement & Foundation Route

- **Decision**: Create `src/app/api/routes/admin.py` with `router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin_token)])` and expose `GET /admin/status` (`operationId="getAdminStatus"`) returning `AdminStatusRead(status="ok")`.
- **Rationale**:
  - Applying `dependencies=[Depends(require_admin_token)]` at the `APIRouter` level guarantees that **every** route added to `admin.router` (now and in future feature specs) automatically requires administrative bearer token validation with zero opt-in gap (FR-001, FR-002).
  - `GET /admin/status` provides a clean, side-effect-free verification/status endpoint returning a typed Pydantic response (`{"status": "ok"}`) that confirms both admin authorization and operational readiness (US2, FR-007).
  - Keeps route handlers thin (no auth logic inside endpoint functions) and honors Constitution Principle II (Layered Architecture: API router/dependency → `AdminAuthService` → `core/security.py`).
- **Alternatives considered**:
  - Per-endpoint `Depends(require_admin_token)`: Risk of accidentally forgetting the dependency when future admin routes are added; violates FR-001 / Edge Cases ("no opt-in gap").
  - ASGI middleware matching `/admin` path prefix: Works at runtime, but does NOT automatically register the `adminBearerAuth` security scheme on `/admin/*` operations in FastAPI's generated OpenAPI specification, risking OpenAPI parity drift (Principle VI).

### 5. Uniform Error Semantics & Language Policy

- **Decision**: Register an `InvalidAdminTokenError` exception handler in `src/app/main.py` returning HTTP `401 Unauthorized` with JSON body `{"detail": "Token de administrador no válido o ausente"}`.
- **Rationale**:
  - Matches existing `InvalidSessionError` (`401`, `{"detail": "Sesión no válida o ausente"}`) and Constitution Technical Constraints ("Spanish for applicable user-facing API messages").
  - Returns the exact same status code (`401`) and body across missing header, non-Bearer scheme, blank/malformed token, invalid/retired token, customer session token, and unconfigured server token—preventing information leakage about whether `ADMIN_TOKEN` is configured or whether a token partially matched (FR-003, FR-005, FR-006).
- **Alternatives considered**:
  - Returning `503 Service Unavailable` when `ADMIN_TOKEN` is unconfigured: Leaks server configuration state to unauthenticated callers; returning uniform `401` fails closed without disclosing configuration internals.
  - Returning `403 Forbidden` for wrong token vs `401` for missing token: Leaks whether a credential was parsed vs unrecognized; uniform `401` satisfies FR-003 ("consistent, uniform authorization failure message").
