from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.classrooms import router as classrooms_router
from app.api.glossary import router as glossary_router
from app.api.ws_classroom import router as ws_router
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    version="0.5.0",
    debug=settings.DEBUG,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(classrooms_router, prefix="/api/v1")
app.include_router(glossary_router, prefix="/api/v1")
app.include_router(ws_router, prefix="/api/v1")


@app.get("/health", tags=["System"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "environment": settings.ENVIRONMENT}