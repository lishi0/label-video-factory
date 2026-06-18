from datetime import UTC, datetime

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import settings
from app.database import engine
from app.health import check_postgres, check_redis
from app.routers import ai_content, analytics, assets, auth, brands, products, projects, review, timeline, trends


class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: str


class ReadyResponse(BaseModel):
    status: str
    checks: dict[str, str]


app = FastAPI(
    title="Label Video Factory API",
    version="0.7.0",
    description="标签打印机行业智能短视频生产系统 API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth.router)
api_v1.include_router(brands.router)
api_v1.include_router(products.router)
api_v1.include_router(projects.router)
api_v1.include_router(trends.router)
api_v1.include_router(ai_content.router)
api_v1.include_router(assets.router)
api_v1.include_router(timeline.router)
api_v1.include_router(review.router)
api_v1.include_router(analytics.router)
app.include_router(api_v1)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="api",
        timestamp=datetime.now(UTC).isoformat(),
    )


@app.get("/ready", response_model=ReadyResponse)
async def ready() -> ReadyResponse:
    pg_ok, pg_msg = await check_postgres(engine)
    redis_ok, redis_msg = await check_redis()
    checks = {
        "postgres": "ok" if pg_ok else pg_msg,
        "redis": "ok" if redis_ok else redis_msg,
    }
    all_ok = pg_ok and redis_ok
    return ReadyResponse(status="ok" if all_ok else "degraded", checks=checks)
