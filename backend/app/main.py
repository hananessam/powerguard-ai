from fastapi import FastAPI

from app.routes import health

app = FastAPI(title="PowerGuard AI")

# Outside /api/v1: it is for whoever runs the server, not for the app.
app.include_router(health.router)
