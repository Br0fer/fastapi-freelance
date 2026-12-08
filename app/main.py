from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import app.core.models_registry
from app.core.config import settings
from app.core.exceptions import AppError
from app.modules.applications.router import router as applications_router
from app.modules.auth.router import router as auth_router
from app.modules.reviews.router import router as reviews_router
from app.modules.submissions.router import router as submissions_router
from app.modules.tasks.router import router as tasks_router
from app.modules.wallets.router import router as wallets_router

app = FastAPI(title=settings.app_name, debug=settings.debug)
app.include_router(auth_router)
app.include_router(router=tasks_router)
app.include_router(router=wallets_router)
app.include_router(router=applications_router)
app.include_router(router=reviews_router)
app.include_router(router=submissions_router)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
