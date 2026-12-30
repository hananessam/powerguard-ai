from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends


def get_now() -> datetime:
    """The current time, as a dependency so that tests can pass their own."""
    return datetime.now(UTC)


NowDep = Annotated[datetime, Depends(get_now)]
