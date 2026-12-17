class InvalidSessionError(Exception):
    """Raised when a session credential is missing or unknown."""


class IdentitySuspendedError(Exception):
    """Raised when an identity is suspended for acceptable use."""


class DuplicateIdentifierError(Exception):
    """Raised when email already belongs to another identity."""


class AlreadyRegisteredError(Exception):
    """Raised when registration is attempted on an already registered identity."""


class InvalidAdminTokenError(Exception):
    """Raised when an administrative access token is missing, invalid, or unconfigured."""