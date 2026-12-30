from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError

from app.errors import refuse_by_rule, refuse_invalid_request
from app.routes import auth, devices, health, meters, sites, spaces
from app.services.errors import RuleError

app = FastAPI(title="PowerGuard AI")
app.add_exception_handler(RequestValidationError, refuse_invalid_request)
app.add_exception_handler(RuleError, refuse_by_rule)

# Outside /api/v1: it is for whoever runs the server, not for the app.
app.include_router(health.router)

api = APIRouter(prefix="/api/v1")
for part in (auth, sites, spaces, devices, meters):
    api.include_router(part.router)
app.include_router(api)
