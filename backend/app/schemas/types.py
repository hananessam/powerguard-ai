from typing import Annotated

from pydantic import StringConstraints

# PostgreSQL cannot store the null character in text.
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00]+$"
    ),
]
