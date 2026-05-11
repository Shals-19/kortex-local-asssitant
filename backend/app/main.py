from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.routers.api import router
from app.services.seed import seed_personalities


settings = get_settings()

app = FastAPI(title="KORTEX API", version="4.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.on_event("startup")
async def startup() -> None:
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    await init_db()
    async with SessionLocal() as session:
        await seed_personalities(session)


@app.get("/")
async def root() -> dict[str, str]:
    return {"name": "KORTEX", "docs": "/docs", "api": "/api/v1"}
