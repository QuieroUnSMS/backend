# Feature Specification: Active Session Logout

**Feature Branch**: `003-user-logout`

**Created**: 2026-12-14

**Status**: Draft

**Input**: User description: "a logout route to logout the active session the user has" slug=user-logout

## Clarifications

### Session 2026-12-14

- Q: Who should be allowed to log out? → A: Both guest and registered sessions (anyone with an active session can log out to protect privacy on shared devices).
- Q: What should happen if a suspended identity requests logout? → A: Allow logout so a suspended user can still revoke their active session on a device, while keeping the identity suspended.
- Q: How should the system handle a repeated logout request with an already-logged-out session credential? → A: Succeed idempotently, treating repeated logout of an already-ended session as a harmless success.
- Q: What should happen to the user's identity and saved activity upon logout? → A: Preserve everything (identity, email, checkout state, purchase history); only invalidate the active session credential.
- Q: Should logout terminate only the current active session or all sessions for the identity? → A: Current active session only; leave any other sessions untouched.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Log out of an active session (Priority: P1)

As a user (guest or registered) with an active session, I want to log out of my current session so that my session credential is immediately invalidated and can no longer be used to view or modify my identity, checkout state, or purchase history—especially after using a shared or public device.

**Why this priority**: Ending an active session on demand is the core privacy and security capability requested by the feature and delivers immediate user value on its own.

**Independent Test**: Start an active session (for both a guest and a registered identity) with saved activity, perform logout, and verify that every subsequent attempt to access profile details, upgrade registration, read or write checkout state, view or add purchase history, or resume the session with that credential is rejected, while the underlying identity and its saved records remain intact.

**Acceptance Scenarios**:

1. **Given** a registered user with an active session, **When** they request to log out, **Then** the system confirms the logout and permanently invalidates that active session credential.
2. **Given** a guest user with an active session, **When** they request to log out, **Then** the system confirms the logout and permanently invalidates that active session credential.
3. **Given** a session credential that has been logged out, **When** anyone presents that credential to access any protected capability (such as profile, registration, checkout state, or purchase history), **Then** the system rejects the request as unauthenticated and exposes no identity or activity data.
4. **Given** a session credential that has been logged out, **When** anyone presents that credential to resume a session, **Then** the system rejects the credential rather than restoring the ended session.
5. **Given** an identity with saved checkout state and purchase history (and optionally an email if registered), **When** the user logs out of their active session, **Then** the underlying identity and its saved activity are preserved without deletion, and any other separate active session belonging to that identity remains unaffected.

---

### User Story 2 - Start a fresh session after logging out (Priority: P2)

As a user who has logged out on a device, I want subsequent visits on that same device to start cleanly with a brand-new session rather than carrying over my ended session, so that another person or a fresh visit cannot see my prior activity.

**Why this priority**: Logging out on a shared or reused device is only complete from a user-experience perspective when starting anew cleanly creates an isolated guest session with no link to the previous identity.

**Independent Test**: Log out an active session that holds saved checkout state and purchase history, discard the old credential on the client, initiate a new session without presenting the invalidated credential, and verify that a brand-new guest identity with empty activity is issued and cannot access the prior identity's records.

**Acceptance Scenarios**:

1. **Given** a user has logged out and the client no longer presents the ended session credential, **When** a new session is started on that client, **Then** the system issues a distinct new guest identity and a new session credential separate from the logged-out identity.
2. **Given** a new guest session started after a logout, **When** the user views their profile, checkout state, or purchase history, **Then** none of the previously logged-out identity's data is visible or modifiable.

---

### User Story 3 - Handle repeated, suspended, and invalid logout attempts safely (Priority: P3)

As a user or client application, I need repeated logout retries and logout attempts from suspended identities to succeed cleanly, while requests without a recognized session credential are safely rejected as unauthenticated.

**Why this priority**: Idempotent retries prevent unnecessary client failures on flaky networks, allowing suspended users to revoke their own session protects shared-device privacy without relaxing acceptable-use enforcement, and rejecting unknown credentials protects unauthenticated callers from misuse.

**Independent Test**: Request logout with (a) no session credential, (b) an unknown or malformed credential, (c) an already-logged-out credential, and (d) a credential belonging to a suspended identity; confirm (a) and (b) are rejected as unauthenticated, (c) succeeds idempotently without reactivating the session, and (d) succeeds by revoking the session while keeping the identity suspended.

**Acceptance Scenarios**:

1. **Given** a logout request with no session credential or with an unknown or malformed credential, **When** the system processes the request, **Then** it rejects the request with a clear, user-safe unauthenticated outcome.
2. **Given** a session credential that was already logged out, **When** logout is requested again with that same credential, **Then** the system succeeds idempotently with a normal logout confirmation while keeping the session permanently invalidated for all other capabilities.
3. **Given** a session credential belonging to a suspended identity, **When** logout is requested, **Then** the system succeeds and permanently invalidates that session credential while preserving the identity's suspended status and exposing no protected data.

---

### Edge Cases

- **Concurrent logout requests for the same session**: If two logout requests arrive simultaneously with the same active session credential, both succeed cleanly and idempotently without error or inconsistent state, leaving the session permanently invalidated.
- **Immediate invalidation with no grace window**: A protected request arriving immediately after logout completes MUST be rejected; the ended credential cannot be reused even briefly.
- **Multiple active sessions on one identity**: Logging out terminates only the single active session presented in the request; any other active sessions belonging to the same identity continue operating normally.
- **Suspended identity after logout**: Logging out revokes the session credential without lifting or altering the identity's suspension; any subsequent attempt to use that credential for protected capabilities or session resumption is rejected, while repeated logout remains idempotent.
- **Guest logout irreversibility**: Because guest identities do not have an email or sign-in mechanism, logging out permanently severs client access to that guest identity's saved checkout state and purchase history (the records remain preserved per retention policy, not deleted).
- **Registered logout prior to sign-in availability**: Logging out ends access on the current client while preserving the registered account and its unique email reservation until a future sign-in capability is introduced.
- **Cross-user isolation**: Logging out one user's active session never invalidates, modifies, or exposes any other user's session or data.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide a logout capability that allows any user with an active session (guest or registered, including suspended identities) to end their current active session.
- **FR-002**: System MUST authenticate every logout request using the presented session credential and verify that it corresponds to a known, previously issued session credential.
- **FR-003**: Upon logout of an active session, the system MUST immediately and permanently invalidate the presented session credential so that it can never again be used to access protected capabilities or resume the session.
- **FR-004**: System MUST scope logout strictly to the single session identified by the presented credential and MUST NOT invalidate other active sessions belonging to the same identity or to any other identity.
- **FR-005**: System MUST preserve the underlying identity (including registration status, email if registered, and suspension status) and all identity-owned records (checkout state and purchase history) when a session is logged out; logout MUST NOT delete identity or activity data or alter suspension status.
- **FR-006**: System MUST reject any subsequent attempt to use a logged-out session credential for protected capabilities or session resumption with the same unauthenticated outcome used for unknown or invalid credentials.
- **FR-007**: System MUST handle repeated logout requests presenting an already-logged-out session credential idempotently by returning a successful logout confirmation without reactivating the session or altering other state.
- **FR-008**: System MUST reject logout requests that omit a session credential or present an unknown or malformed credential with a clear, user-safe unauthenticated outcome.
- **FR-009**: System MUST allow a suspended identity to log out and permanently invalidate its active session credential, while keeping the identity suspended and returning no protected profile or activity data.
- **FR-010**: After a session has been logged out, the system MUST allow a client that starts a session without presenting the invalidated credential to receive a brand-new guest identity and fresh session credential completely isolated from the logged-out identity.
- **FR-011**: System MUST handle concurrent logout requests for the same active session safely and idempotently so that the session is reliably ended, competing requests succeed cleanly, and no inconsistent state is left behind.
- **FR-012**: System MUST confirm successful logout clearly without returning sensitive internal state or another identity's data, and any user-facing messages returned MUST be in Spanish, consistent with the platform's primary market language convention.

### Key Entities *(include if feature involves data)*

- **Session credential**: An opaque, server-issued credential representing one client session bound to a single identity. Retains an active vs. ended (invalidated) lifecycle state so that terminated credentials are permanently rejected on protected capabilities and session resumption while remaining recognizable as already ended for idempotent logout retries.
- **Identity**: The existing representation of a visitor or registered account holder (guest or registered status, optional email, suspension state) that owns checkout state and purchase history. Remains unchanged when one of its sessions is logged out.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In acceptance testing, 100% of valid logout requests (across guest, registered, and suspended active sessions) succeed and immediately block reuse of the logged-out credential across all protected capabilities and session resumption attempts on the very next request.
- **SC-002**: In acceptance testing, 100% of logged-out sessions leave their underlying identity profile, suspension status, registered email uniqueness reservation, checkout state, and purchase history completely intact and unaltered.
- **SC-003**: In acceptance testing, 100% of repeated logout requests with an already-logged-out credential succeed idempotently, while 100% of logout requests with missing, malformed, or unknown credentials are rejected with a consistent unauthenticated outcome.
- **SC-004**: In acceptance testing, 100% of clients initiating a fresh session without the old credential after logout receive a distinct new guest identity with zero access to the previous identity's records.
- **SC-005**: Users can end an active session in a single action with immediate confirmation, directly supporting privacy protection on shared or public devices.

## Assumptions

- This feature builds on the existing guest-first unified identity and session model defined in `001-user-registration`.
- Both guest users and registered users are allowed to log out of their active session, since both hold session credentials linked to private activity (checkout state and purchase history).
- Logout terminates only the single active session presented in the request; logging out of all active sessions/devices simultaneously is out of scope for this feature.
- Explicit sign-in or account recovery (such as password, magic link, or email OTP login) is out of scope for this feature; after logging out, re-accessing a registered account awaits a separate sign-in feature.
- Client applications are expected to discard their locally stored session credential after logout, but security relies on server-side invalidation so that even a retained or replayed credential cannot regain access.
- Suspended identities are explicitly permitted to log out to clear their device session, as logout only revokes access rather than granting any platform capability; all other protected capabilities continue enforcing the standard suspension refusal.
- Repeated logout of an already-invalidated credential is treated as idempotent success, which implies the system retains a lightweight ended-session state rather than forgetting the credential ever existed.
- User-facing error and status messages follow the platform's primary market convention (Spanish where user-facing messages apply).
