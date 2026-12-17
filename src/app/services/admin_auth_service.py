from pydantic import SecretStr

from app.core.exceptions import InvalidAdminTokenError
from app.core.security import verify_constant_time_token


class AdminAuthService:
    """Validates static operator-configured administrative bearer tokens."""

    def __init__(self, configured_token: SecretStr | None) -> None:
        self._configured_token = configured_token

    def verify_token(self, presented_token: str | None) -> None:
        """Verify presented token in constant time; fail closed if unconfigured or blank."""
        if self._configured_token is None:
            raise InvalidAdminTokenError()

        expected = self._configured_token.get_secret_value()
        if not expected or not expected.strip():
            raise InvalidAdminTokenError()

        if presented_token is None or not presented_token.strip():
            raise InvalidAdminTokenError()

        if not verify_constant_time_token(presented_token, expected):
            raise InvalidAdminTokenError()
