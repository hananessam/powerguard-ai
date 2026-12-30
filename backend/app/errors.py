from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.services.errors import Conflict, Invalid, NotFound, RuleError

RULE_STATUS = {
    NotFound: status.HTTP_404_NOT_FOUND,
    Conflict: status.HTTP_409_CONFLICT,
    Invalid: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


async def refuse_invalid_request(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """FastAPI's usual 422 reply, without the sent values: they can hold a password."""
    detail = [
        {key: value for key, value in item.items() if key != "input"}
        for item in error.errors()
    ]
    return JSONResponse(
        {"detail": jsonable_encoder(detail)},
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


async def refuse_by_rule(request: Request, error: RuleError) -> JSONResponse:
    return JSONResponse(
        {"detail": error.message}, status_code=RULE_STATUS[type(error)]
    )
