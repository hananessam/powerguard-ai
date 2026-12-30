import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError

from app.errors import refuse_by_rule, refuse_invalid_request
from app.jobs.scheduler import running_scheduler
from app.routes import (
    auth,
    devices,
    health,
    insights,
    meters,
    notifications,
    readings,
    reports,
    sites,
    spaces,
)
from app.services.errors import RuleError

logging.basicConfig(format="%(levelname)s:     [%(name)s] %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    with running_scheduler():
        yield


app = FastAPI(title="PowerGuard AI", lifespan=lifespan)
app.add_exception_handler(RequestValidationError, refuse_invalid_request)
app.add_exception_handler(RuleError, refuse_by_rule)

# Outside /api/v1: it is for whoever runs the server, not for the app.
app.include_router(health.router)

api = APIRouter(prefix="/api/v1")
for part in (auth, sites, spaces, devices, meters, readings, reports, insights, notifications):
    api.include_router(part.router)
app.include_router(api)
