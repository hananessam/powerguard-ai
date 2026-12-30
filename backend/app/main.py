from fastapi import APIRouter, FastAPI
from fastapi.exceptions import RequestValidationError

from app.errors import refuse_invalid_request
from app.routes import auth, health

app = FastAPI(title="PowerGuard AI")
app.add_exception_handler(RequestValidationError, refuse_invalid_request)

# Outside /api/v1: it is for whoever runs the server, not for the app.
app.include_router(health.router)

api = APIRouter(prefix="/api/v1")
api.include_router(auth.router)
app.include_router(api)
