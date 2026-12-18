import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .routes import admin, auth, device, monitoring, notifications, operations, violations


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="LabGuard API", lifespan=lifespan)
for module in (device, auth, admin, monitoring, operations, notifications, violations):
    app.include_router(module.router)

# Frontend ayrı bir adresten çalışır; izin verilenler virgülle ayrılır.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
