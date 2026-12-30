"""What a rule can answer instead of a result. `app/errors.py` turns each into
an HTTP reply, so the endpoints do not have to."""


class RuleError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFound(RuleError):
    """It does not exist, or it belongs to someone else: the reply is the same."""


class Invalid(RuleError):
    """The request breaks a rule that its shape alone does not show."""


class Conflict(RuleError):
    """The request is valid, but not with what is already saved."""
