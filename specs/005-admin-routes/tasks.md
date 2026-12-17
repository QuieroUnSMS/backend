---

description: "Actionable, dependency-ordered TDD task list for Token-Protected Admin Routes (005-admin-routes)"
---

# Tasks: Token-Protected Admin Routes

**Input**: Design documents from `/specs/005-admin-routes/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/openapi.yaml`, `quickstart.md`

**Tests**: Required — QuieroUnSMS Constitution Principle I (Test-Driven Development) is NON-NEGOTIABLE. Every behavioral change follows Red–Green–Refactor (write tests first, confirm failure, implement until passing).

**Organization**: Tasks are grouped by user story so each story can be implemented and tested independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (`[US1]`, `[US2]`, `[US3]`)
- Exact repository-relative file paths are included in every task description

## Path Conventions

- Single Python package under `src/app/` and Pytest suites under `tests/unit/` and `tests/integration/`
- Canonical OpenAPI contract at repository root `openapi.yaml`
- Environment template at repository root `.env.example` (`.env` is gitignored)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Document the administrative token environment variable in `.env.example` without introducing any new external dependencies or database migrations

- [X] T001 Update `.env.example` at repository root to document `ADMIN_TOKEN=` (empty placeholder with an operator comment instructing to set a strong secret in local/deployment `.env` and never commit real tokens) alongside `DATABASE_URL`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core settings, exception, and constant-time comparison primitives that block all user stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 [P] Write failing unit tests for `verify_constant_time_token` (exact match, case mismatch, leading/trailing whitespace mismatch, truncated/prefix mismatch, UTF-8 characters) in `tests/unit/test_admin_auth_service.py`
- [X] T003 [P] Add `InvalidAdminTokenError(Exception)` (never embedding token values in exception messages) in `src/app/core/exceptions.py`
- [X] T004 [P] Add `admin_token: SecretStr | None = None` (mapped from `ADMIN_TOKEN` via `.env` / environment, defaulting to `None`, masked in `repr`/`str`) to `Settings` in `src/app/core/config.py`
- [X] T005 Implement `verify_constant_time_token(presented: str, expected: str) -> bool` using `secrets.compare_digest(presented.encode("utf-8"), expected.encode("utf-8"))` in `src/app/core/security.py` and verify `T002` passes

**Checkpoint**: Core secret-config, exception, and constant-time comparison primitives are tested and ready — user story implementation can begin

---

## Phase 3: User Story 1 - Enforce token-only access across all administrative routes (Priority: P1) 🎯 MVP

**Goal**: Enforce fail-closed, exact constant-time `Authorization: Bearer <admin_token>` verification across the entire `/admin` namespace via `AdminAuthService` and `require_admin_token`, returning uniform HTTP `401 Unauthorized` Spanish errors (`{"detail": "Token de administrador no válido o ausente"}`) with zero secret leakage, zero attempt logging, and strict bidirectional isolation from customer session credentials.

**Independent Test**: Run `AdminAuthService` unit tests and HTTP guard integration tests confirming (a) missing `Authorization` header, non-Bearer schemes (`Basic`), empty/whitespace-only bearer tokens, wrong/case-variant/extra-whitespace tokens, and unconfigured/blank `ADMIN_TOKEN` all fail closed with uniform `401` `{"detail": "Token de administrador no válido o ausente"}` and zero echoed secrets or emitted log records; (b) a live customer `POST /session` bearer token is rejected on the admin guard; (c) `ADMIN_TOKEN` is rejected on `GET /me`; and (d) the exact configured `ADMIN_TOKEN` passes the admin guard.

### Tests for User Story 1 (TDD — write first, confirm FAIL) ⚠️

- [X] T006 [P] [US1] Write failing unit tests for `AdminAuthService.verify_token` in `tests/unit/test_admin_auth_service.py` covering valid exact token acceptance, missing/`None` token rejection, empty/whitespace-only token rejection, case-variant and extra-whitespace rejection, fail-closed rejection when `configured_token` is `None`/empty/whitespace-only, zero token value in exception messages, and zero log records emitted on authorized or unauthorized attempts (`caplog`)
- [X] T007 [P] [US1] Write failing integration tests in `tests/integration/test_admin_routes_api.py` verifying `require_admin_token` + `admin.router` namespace guard behavior (missing header, `Basic` scheme, empty `Bearer `, wrong token, case/whitespace mismatch, unconfigured/blank `ADMIN_TOKEN` fail-closed, uniform `401` body `{"detail": "Token de administrador no válido o ausente"}` with zero secret echo, live customer `POST /session` bearer token rejected on admin guard, and `ADMIN_TOKEN` rejected on `GET /me`)

### Implementation for User Story 1

- [X] T008 [US1] Implement `AdminAuthService` in `src/app/services/admin_auth_service.py` (accepting `configured_token: SecretStr | None`; fail-closed if `configured_token` is `None` or `configured_token.get_secret_value().strip() == ""`; rejecting `presented_token` if `None` or `presented_token.strip() == ""`; validating exact byte match via `verify_constant_time_token` without trimming or case-folding; raising `InvalidAdminTokenError`; performing zero attempt logging)
- [X] T009 [US1] Add `_admin_bearer = HTTPBearer(bearerFormat="opaque", scheme_name="adminBearerAuth", auto_error=False)`, `get_app_settings()`, `get_admin_auth_service()`, and `require_admin_token()` in `src/app/api/dependencies.py`
- [X] T010 [US1] Create protected `router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin_token)])` in `src/app/api/routes/admin.py`
- [X] T011 [US1] Register `@app.exception_handler(InvalidAdminTokenError)` returning `401` JSON `{"detail": "Token de administrador no válido o ausente"}` and include `admin.router` in `src/app/main.py`, verifying `T006` and `T007` pass

**Checkpoint**: User Story 1 is independently functional and tested — token-only fail-closed admin protection and customer-session isolation are verified

---

## Phase 4: User Story 2 - Verify administrative access via a protected foundation route (Priority: P1)

**Goal**: Expose `GET /admin/status` (`operationId="getAdminStatus"`) inside the token-protected `/admin` namespace returning `AdminStatusRead` (`{"status": "ok"}`), prove namespace-wide protection inheritance for any route attached to `admin.router`, and merge the contract into root `openapi.yaml` (`0.5.0`) with verified parity.

**Independent Test**: Call `GET /admin/status` with valid `Authorization: Bearer <ADMIN_TOKEN>` (`200 OK`, `{"status": "ok"}`) and without a valid token (`401`); confirm a newly attached route on `admin.router` automatically enforces `require_admin_token` with no per-route opt-in; and run `tests/integration/test_openapi_parity.py` confirming exact parity between root `openapi.yaml` (`0.5.0`) and `app.openapi()`.

### Tests for User Story 2 (TDD — write first, confirm FAIL) ⚠️

- [X] T012 [P] [US2] Write failing integration tests in `tests/integration/test_admin_routes_api.py` verifying `GET /admin/status` returns `200` with `{"status": "ok"}` for valid `Authorization: Bearer <ADMIN_TOKEN>`, returns `401` for unauthorized callers and customer session tokens, and verifying any route mounted on `admin.router` inherits token enforcement automatically without per-route dependencies
- [X] T013 [P] [US2] Update OpenAPI contract parity tests in `tests/integration/test_openapi_parity.py` to assert `info.version == "0.5.0"`, `/admin/status` `get` operation (`operationId == "getAdminStatus"`, `"200"` and `"401"` responses, `[{"adminBearerAuth": []}]` security), `components.securitySchemes.adminBearerAuth` (`type: http`, `scheme: bearer`, `bearerFormat: opaque`), and `components.schemas.AdminStatusRead` (`required: ["status"]`, `status` enum `["ok"]`)

### Implementation for User Story 2

- [X] T014 [P] [US2] Create `AdminStatusRead(BaseModel)` with required field `status: Literal["ok"] = "ok"` in `src/app/schemas/admin.py`
- [X] T015 [US2] Add `GET /status` (`operation_id="getAdminStatus"`, `response_model=AdminStatusRead`, `responses={401: {"description": "Missing, invalid, malformed, retired, or unconfigured administrative token"}}`) to `admin.router` in `src/app/api/routes/admin.py`
- [X] T016 [US2] Bump `FastAPI` version from `"0.4.0"` to `"0.5.0"` in `src/app/main.py` and merge `specs/005-admin-routes/contracts/openapi.yaml` into repository root `openapi.yaml` (`info.version: 0.5.0`, `adminBearerAuth` security scheme, `/admin/status` `get` path, and `AdminStatusRead` schema), verifying `T012` and `T013` pass

**Checkpoint**: User Stories 1 and 2 are both complete, independently testable, and in exact OpenAPI contract parity

---

## Phase 5: User Story 3 - Provision and rotate the static administrative access token safely (Priority: P2)

**Goal**: Prove `.env` provisioning of `ADMIN_TOKEN` via `pydantic-settings` (`SecretStr` masking, fail-closed `None` default when omitted) and verify immediate invalidation of retired tokens upon rotation.

**Independent Test**: Load `Settings` from a temporary `.env` file verifying `ADMIN_TOKEN` parsing, `None` default when absent, and `SecretStr` masking in `repr`/`str`; rotate `ADMIN_TOKEN` and clear `get_settings` cache to confirm the retired token immediately returns `401` on `GET /admin/status` while the new token returns `200`.

### Tests for User Story 3 (TDD) ⚠️

- [X] T017 [P] [US3] Write unit tests in `tests/unit/test_admin_auth_service.py` verifying `Settings(_env_file=...)` loads `ADMIN_TOKEN` from a `.env` file, defaults `admin_token` to `None` when omitted, and masks the secret in `repr(settings)` and `str(settings)`
- [X] T018 [P] [US3] Write integration tests in `tests/integration/test_admin_routes_api.py` verifying token rotation on `GET /admin/status` (valid initial `ADMIN_TOKEN` returns `200`; replacing `ADMIN_TOKEN` via `monkeypatch.setenv` and `get_settings.cache_clear()` immediately rejects the retired token with `401` and accepts the new token with `200`)

### Verification / Hardening for User Story 3

- [X] T019 [US3] Confirm `.env.example` documents `ADMIN_TOKEN=` cleanly (empty placeholder, no real secret) and verify `.env` loading and rotation behavior in `src/app/core/config.py` passes `T017` and `T018`

**Checkpoint**: All three user stories (US1, US2, US3) are independently tested and verified

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Full-suite regression verification and end-to-end quickstart validation across all stories

- [X] T020 Run the full Pytest suite (`uv run pytest`) to verify all unit tests, integration tests, OpenAPI parity checks, and existing customer-facing tests (`session`, `me`, `numbers`) pass with zero regressions
- [X] T021 Validate all end-to-end scenarios documented in `specs/005-admin-routes/quickstart.md` (`.env.example` → `.env`, `.gitignore` exclusion, authorized/unauthorized/fail-closed/isolation/rotation flows, zero attempt logging, and `/docs` parity)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — starts immediately (`T001`).
- **Phase 2 (Foundational)**: Depends on Phase 1 — **BLOCKS** all user stories (`T002`–`T005`).
- **Phase 3 (User Story 1 — P1 🎯 MVP)**: Depends on Phase 2 (`T006`–`T011`).
- **Phase 4 (User Story 2 — P1)**: Depends on Phase 3 (`admin.router` and `require_admin_token` from `T009`–`T011`) (`T012`–`T016`).
- **Phase 5 (User Story 3 — P2)**: Depends on Phase 4 (`GET /admin/status` for rotation integration test `T018`; `T017` depends only on Phase 2 `T004`) (`T017`–`T019`).
- **Phase 6 (Polish)**: Depends on completion of Phases 1–5 (`T020`–`T021`).

### Within Each Phase (TDD Discipline)

- Write unit/integration tests FIRST and run them to confirm they FAIL (Red).
- Implement minimal production code following `API → Service → Core` layering until tests PASS (Green).
- Refactor while keeping tests green before advancing to the next story.

### Parallel Opportunities

- **Phase 2**: `T002`, `T003`, and `T004` modify separate files (`tests/unit/test_admin_auth_service.py`, `src/app/core/exceptions.py`, `src/app/core/config.py`) and can run in parallel before `T005`.
- **Phase 3 (US1)**: `T006` and `T007` target different test files (`tests/unit/...` vs `tests/integration/...`) and can run in parallel.
- **Phase 4 (US2)**: `T012` and `T013` target different test files (`test_admin_routes_api.py` vs `test_openapi_parity.py`) and can run in parallel; `T014` (`src/app/schemas/admin.py`) is an independent new file.
- **Phase 5 (US3)**: `T017` and `T018` target different test files (`tests/unit/...` vs `tests/integration/...`) and can run in parallel.

---

## Parallel Example: User Story 1

```bash
# Write both failing test suites for User Story 1 in parallel (Red):
Task: "T006 [P] [US1] Write failing unit tests for AdminAuthService.verify_token in tests/unit/test_admin_auth_service.py"
Task: "T007 [P] [US1] Write failing integration tests in tests/integration/test_admin_routes_api.py"
```

## Parallel Example: User Story 2

```bash
# Write both failing test suites for User Story 2 in parallel (Red):
Task: "T012 [P] [US2] Write failing integration tests for GET /admin/status and router inheritance in tests/integration/test_admin_routes_api.py"
Task: "T013 [P] [US2] Update OpenAPI contract parity tests in tests/integration/test_openapi_parity.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2 — both P1)

1. Complete Phase 1 (Setup: `.env.example`) and Phase 2 (Foundational: `Settings.admin_token`, `InvalidAdminTokenError`, `verify_constant_time_token`).
2. Complete Phase 3 (US1: `AdminAuthService`, `require_admin_token` with `Authorization: Bearer`, `admin.router`, `401` handler, bidirectional customer-session isolation).
3. Complete Phase 4 (US2: `AdminStatusRead`, `GET /admin/status`, `openapi.yaml` `0.5.0` parity).
4. **STOP and VALIDATE**: Confirm all P1 unit, integration, and OpenAPI parity tests pass.

### Incremental Delivery

1. Setup + Foundational → Core secret primitives ready.
2. Add User Story 1 → Token-only fail-closed guard & isolation verified.
3. Add User Story 2 → Live `GET /admin/status` foundation endpoint & OpenAPI `0.5.0` parity verified.
4. Add User Story 3 → `.env` loading, `SecretStr` masking, and token rotation verified.
5. Polish → Full regression suite and `quickstart.md` validation pass cleanly.


---

## Phase 7: Convergence

- [X] T022 Isolate `test_admin_guard_fails_closed_when_token_unconfigured` in `tests/integration/test_admin_routes_api.py` from any local `.env` file by overriding `get_app_settings` (with `Settings(admin_token=None)` / `SecretStr("")` / `SecretStr("   ")`) so the unconfigured fail-closed check always exercises an empty/unset token regardless of workspace `.env` contents per FR-005 / SC-003 (partial)
- [X] T023 Remove the two duplicate shadowed definitions of `test_settings_loads_admin_token_from_env_file_and_masks_secret` and `test_settings_defaults_admin_token_to_none_when_omitted` in `tests/unit/test_admin_auth_service.py` so each `.env` settings test is defined exactly once per T017 (unrequested)
