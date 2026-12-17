---

description: "Task list for Active Session Logout"
---

# Tasks: Active Session Logout

**Input**: Design documents from `/specs/003-user-logout/`

**Prerequisites**: `plan.md` (required), `spec.md` (required for user stories), `research.md`, `data-model.md`, `contracts/openapi.yaml`, `quickstart.md`

**Tests**: Included — required by Constitution Principle I (Test-Driven Development is non-negotiable). Write tests FIRST and verify they FAIL before implementing production code.

**Organization**: Tasks are grouped by user story (`US1` → `US2` → `US3`) to enable independent implementation, testing, and incremental delivery.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`)
- Exact repository-relative file paths are included in every task description

## Path Conventions

- Single-project backend layout at repository root: `src/app/`, `tests/unit/`, `tests/integration/`, `alembic/versions/`, `openapi.yaml`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify baseline environment, existing test suite, and Alembic revision head before making changes

- [X] T001 Verify Python 3.15.2 environment, baseline passing Pytest suite (`tests/unit/test_session_service.py`, `tests/integration/test_identity_api.py`), and Alembic head revision `004_drop_identity_phone` (`alembic/versions/004_drop_identity_phone.py`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Database schema, ORM model, and repository persistence layer for session revocation — **blocks all user stories**

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 Add `revoked_at: Mapped[datetime | None]` column (`DateTime(timezone=True), nullable=True`; `NULL` = active; non-`NULL` = permanently ended UTC timestamp of first logout) to `SessionCredential` in `src/app/models/identity.py`
- [X] T003 Create Alembic migration `alembic/versions/005_add_session_revoked_at.py` (`revision = "005_add_session_revoked_at"`, `down_revision = "004_drop_identity_phone"`) adding nullable `TIMESTAMPTZ` column `revoked_at` to `session_credentials` in `upgrade()` and dropping `revoked_at` in `downgrade()`
- [X] T004 [P] Extend `SessionCredentialRepositoryProtocol` in `src/app/repositories/protocols.py` with `get_by_hash(self, token_hash: str, *, touch_last_used: bool = True) -> SessionCredential | None` and `revoke(self, credential_id: uuid.UUID, when: datetime) -> None`
- [X] T005 Update `SqlAlchemySessionCredentialRepository` in `src/app/repositories/session_credential_repository.py` so `get_by_hash(token_hash, *, touch_last_used=True)` updates `last_used_at` only when `touch_last_used=True` and `credential.revoked_at is None`, and implement atomic `revoke(credential_id, when)` using `UPDATE session_credentials SET revoked_at = :when WHERE id = :id AND revoked_at IS NULL`

**Checkpoint**: Foundation ready — `session_credentials.revoked_at` and repository revocation primitives are in place; user story implementation can now begin

---

## Phase 3: User Story 1 - Log out of an active session (Priority: P1) 🎯 MVP

**Goal**: Allow any user (guest or registered) with an active session to terminate only that active session via `DELETE /session` → `204`, immediately blocking subsequent use of the revoked credential on all protected routes and `POST /session` (`401`) while preserving the identity, email, checkout state, purchase history, and any sibling sessions (`FR-001`–`FR-006`, `FR-012`)

**Independent Test**: Start active guest and registered sessions with saved checkout state and purchase history, call `DELETE /session` → `204`, verify every subsequent protected route and `POST /session` with the revoked bearer returns `401` (`"Sesión no válida o ausente"`), verify underlying identity/activity remain intact, and verify revoking one credential on an identity with two active credentials leaves the sibling credential working (`200`)

### Tests for User Story 1 (write FIRST — confirm FAIL before implementation) ⚠️

- [X] T006 [P] [US1] Update existing `MagicMock` credential fixtures in `tests/unit/test_session_service.py` to set `revoked_at=None` and add failing unit tests verifying `SessionService.resolve` raises `InvalidSessionError` when `credential.revoked_at is not None` (checked before `identity.suspended_at`) and `SessionService.logout` looks up with `touch_last_used=False` and calls `credentials.revoke(credential.id, ...)` once for active guest and registered sessions
- [X] T007 [P] [US1] Add failing integration tests in `tests/integration/test_session_logout_api.py` covering `DELETE /session` → `204` for active guest and registered sessions, immediate `401` (`"Sesión no válida o ausente"`) on subsequent `GET /me`, `GET`/`PUT /me/checkout-state`, `GET`/`POST /me/purchase-history`, `POST /me/registration`, and `POST /session` with the logged-out bearer, preservation of `identities`, `identity_checkout_states`, and `identity_purchase_history_entries`, and single-session isolation when an identity has two active credentials

### Implementation for User Story 1

- [X] T008 [US1] Update `SessionService.resolve` to raise `InvalidSessionError` when `credential is None or credential.revoked_at is not None` (before loading/checking `identity.suspended_at`) and implement `SessionService.logout(raw_token: str) -> None` (hash token, lookup with `touch_last_used=False`, raise `InvalidSessionError` if `None`, call `self._credentials.revoke(credential.id, datetime.now(timezone.utc))` if `credential.revoked_at is None`) in `src/app/services/session_service.py`
- [X] T009 [US1] Implement thin `DELETE /session` route handler (`operation_id="logoutSession"`, `status_code=204`) in `src/app/api/routes/session.py` using `_optional_bearer = HTTPBearer(auto_error=False)`, raising `InvalidSessionError` if credentials are missing or blank, calling `service.logout(credentials.credentials)`, and returning `Response(status_code=204)`
- [X] T010 [US1] Merge `DELETE /session` (`operationId: logoutSession`, `204` and `401` responses) from `specs/003-user-logout/contracts/openapi.yaml` into repository-root `openapi.yaml` and align FastAPI app `version` in `src/app/main.py` with `openapi.yaml` `info.version`

**Checkpoint**: User Story 1 (MVP) is complete and independently verifiable — active guest and registered sessions can log out cleanly with immediate revocation and full data/sibling-session preservation

---

## Phase 4: User Story 2 - Start a fresh session after logging out (Priority: P2)

**Goal**: Ensure a client that logs out and discards the invalidated credential can initiate a clean new guest session via `POST /session` (no auth) with zero visibility into the logged-out identity's profile, checkout state, or purchase history (`FR-010`, `SC-004`)

**Independent Test**: Log out an active registered session holding checkout state and purchase history, call `POST /session` without an `Authorization` header → `201` with a distinct new `guest` identity and new token, verify `GET /me/checkout-state` and `GET /me/purchase-history` contain none of the previous identity's records, and confirm attempting to register the prior email on the new session returns `409`

### Tests for User Story 2 (write FIRST — verify end-to-end) ⚠️

- [X] T011 [US2] Add integration tests in `tests/integration/test_session_logout_api.py` verifying that after logging out an identity with saved checkout state, purchase history, and registered email, `POST /session` without a bearer token issues a brand-new `guest` identity (`201`, different `identity.id` and `session_token`) with empty checkout state and purchase history, while `POST /me/registration` with the logged-out identity's email returns `409`

### Implementation for User Story 2

- [X] T012 [US2] Verify post-logout session bootstrap isolation across `src/app/api/routes/session.py` (`POST /session`) and `src/app/services/session_service.py` (`bootstrap`), ensuring presenting the logged-out bearer returns `401` and omitting it cleanly creates a new guest identity with no shared state

**Checkpoint**: User Stories 1 and 2 both pass independently — logging out and starting fresh on a shared device yields full isolation

---

## Phase 5: User Story 3 - Handle repeated, suspended, and invalid logout attempts safely (Priority: P3)

**Goal**: Ensure repeated and concurrent logouts of an already-ended session succeed idempotently (`204`), suspended identities can log out (`204`) without lifting suspension or exposing protected data, and missing, malformed, or unknown credentials are rejected with `401` (`"Sesión no válida o ausente"`) (`FR-002`, `FR-007`, `FR-008`, `FR-009`, `FR-011`, `SC-001`–`SC-003`)

**Independent Test**: Send `DELETE /session` with (a) no header, blank bearer, non-Bearer scheme, or unknown token → `401` Spanish error; (b) an already-logged-out credential → `204` idempotently with original `revoked_at` preserved and `GET /me` still `401`; (c) a suspended identity's credential → `204`, `identities.suspended_at` preserved, and `GET /me` afterward returns `401`; and (d) concurrent `DELETE /session` calls for the same token → both `204` with consistent `revoked_at`

### Tests for User Story 3 (write FIRST — confirm FAIL before implementation) ⚠️

- [X] T013 [P] [US3] Add unit tests in `tests/unit/test_session_service.py` verifying `SessionService.logout` raises `InvalidSessionError` for unknown tokens (without calling `revoke`), returns cleanly without calling `revoke` for already-revoked credentials (`revoked_at` non-`None`), and revokes a suspended identity's credential without consulting or altering `identity.suspended_at`
- [X] T014 [P] [US3] Add integration tests in `tests/integration/test_session_logout_api.py` covering missing/blank/non-Bearer/unknown credentials on `DELETE /session` (`401` with Spanish `"Sesión no válida o ausente"`), idempotent repeated `DELETE /session` (`204`, original `revoked_at` preserved, `last_used_at` untouched, `GET /me` still `401`), suspended-identity `DELETE /session` (`204`, `identities.suspended_at` unchanged, subsequent `GET /me` returns `401`), and concurrent `DELETE /session` requests for the same active token (both `204`, single preserved `revoked_at`)

### Implementation for User Story 3

- [X] T015 [US3] Harden bearer extraction in `src/app/api/routes/session.py` (reject missing, whitespace-only, or non-Bearer credentials with `InvalidSessionError`) and verify idempotent/concurrent revocation handling in `src/app/services/session_service.py` and `src/app/repositories/session_credential_repository.py` preserves original `revoked_at`, never mutates `identities.suspended_at`, and never bumps `last_used_at` on logout or revoked-token checks

**Checkpoint**: All three user stories are independently functional and pass unit and integration suites

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: OpenAPI contract parity verification, migration round-trip validation, and quickstart acceptance proof

- [X] T016 [P] Add OpenAPI contract parity test in `tests/integration/test_openapi_parity.py` verifying FastAPI `app.openapi()` paths, HTTP methods, `operationId`, and documented status codes match repository-root `openapi.yaml` (Constitution Principle VI)
- [X] T017 Run full unit and integration Pytest suites (`tests/unit/`, `tests/integration/`) and verify Alembic migration round-trip (`upgrade head` → `downgrade -1` → `upgrade head`) for `alembic/versions/005_add_session_revoked_at.py` against PostgreSQL 18.7
- [X] T018 Execute the manual acceptance table and accounts compliance checklist in `specs/003-user-logout/quickstart.md` against the local API server and confirm `SC-001`–`SC-005` pass

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately (`T001`)
- **Foundational (Phase 2)**: Depends on Phase 1 (`T001`) — **BLOCKS all user stories** (`T002` → `T003` & `T004` in parallel → `T005`)
- **User Story 1 (Phase 3 — P1 MVP)**: Depends on Phase 2 (`T005`)
- **User Story 2 (Phase 4 — P2)**: Depends on Phase 3 (`T008`–`T009`, since fresh post-logout session flow starts from a logged-out session)
- **User Story 3 (Phase 5 — P3)**: Depends on Phase 3 (`T008`–`T009`, extending and hardening `DELETE /session` and `SessionService.logout`)
- **Polish (Phase 6)**: Depends on Phases 3–5 (`T006`–`T015`)

### User Story Dependencies

- **US1 (P1)**: Depends only on Foundational (Phase 2) — standalone MVP delivering active session logout
- **US2 (P2)**: Builds on US1's `DELETE /session` endpoint to verify clean post-logout session restart; independently testable via `T011`
- **US3 (P3)**: Builds on US1's `DELETE /session` endpoint to verify idempotency, concurrency, suspended-identity logout, and invalid credential rejection; independently testable via `T013`–`T014` and can proceed in parallel with US2 if staffed (coordinating edits to `tests/integration/test_session_logout_api.py`)

### Within Each User Story

- Tests MUST be written FIRST and confirmed failing (Red) before production implementation (Green)
- Service logic (`src/app/services/session_service.py`) before route handler (`src/app/api/routes/session.py`)
- Root `openapi.yaml` updated in the same change set as route changes (`T010`)

### Parallel Opportunities

- **Phase 2**: `T003` (`alembic/versions/005_add_session_revoked_at.py`) and `T004` (`src/app/repositories/protocols.py`) can run in parallel after `T002`
- **Phase 3 (US1)**: `T006` (`tests/unit/test_session_service.py`) and `T007` (`tests/integration/test_session_logout_api.py`) can run in parallel
- **Phase 5 (US3)**: `T013` (`tests/unit/test_session_service.py`) and `T014` (`tests/integration/test_session_logout_api.py`) can run in parallel
- **Phase 6**: `T016` (`tests/integration/test_openapi_parity.py`) can be authored in parallel with Phase 5 completion

---

## Parallel Example: User Story 1

```bash
# Write failing unit and integration tests for US1 in parallel (different files):
Task T006: "Update mocks (revoked_at=None) and add unit tests for resolve(revoked) and logout() in tests/unit/test_session_service.py"
Task T007: "Add integration tests for DELETE /session (204), subsequent 401s, data preservation, and sibling-session isolation in tests/integration/test_session_logout_api.py"
```

---

## Parallel Example: User Story 3

```bash
# Write failing unit and integration tests for US3 in parallel (different files):
Task T013: "Add unit tests for unknown token, idempotent retry, and suspended-identity logout in tests/unit/test_session_service.py"
Task T014: "Add integration tests for 401 invalid headers, idempotent 204, suspended 204, and concurrent DELETE /session in tests/integration/test_session_logout_api.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (`T001`)
2. Complete Phase 2: Foundational (`T002`–`T005`)
3. Complete Phase 3: User Story 1 (`T006`–`T010`)
4. **STOP and VALIDATE**: Run `tests/unit/test_session_service.py` and `tests/integration/test_session_logout_api.py` and confirm US1 works end-to-end

### Incremental Delivery

1. Setup + Foundational (`T001`–`T005`) → Revocation persistence ready
2. Add User Story 1 (`T006`–`T010`) → Core `DELETE /session` + `openapi.yaml` update (MVP!)
3. Add User Story 2 (`T011`–`T012`) → Verified clean post-logout fresh guest restart
4. Add User Story 3 (`T013`–`T015`) → Verified idempotency, concurrency, suspended-identity logout, and invalid-header rejection
5. Complete Polish (`T016`–`T018`) → OpenAPI parity test, migration round-trip, and quickstart validation

---

## Notes

- All tasks follow strict TDD per Constitution Principle I: write/update tests first, verify failure, implement minimal code to pass, then refactor
- Do **not** delete `session_credentials` rows on logout (soft-revocation via `revoked_at` is required for idempotent retries per `FR-007`)
- Do **not** delete or mutate `identities`, `identity_checkout_states`, or `identity_purchase_history_entries` on logout (`FR-005`)
- Do **not** lift `identities.suspended_at` on logout (`FR-009`)
- Do **not** revoke sibling `session_credentials` rows belonging to the same identity (`FR-004`)
