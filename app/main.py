from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import Settings
from app.routers import generate, health

settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title="testgen-service",
    description="API Test Case Generator — generates pytest test cases from API descriptions",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(generate.router)
