"""DataBuddy-BI FastAPI application entry point."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api.nlq import router as nlq_router
from app.api.contracts import router as contracts_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hooks — future: connect DB pools, warm up LLM clients."""
    yield


app = FastAPI(
    title="DataBuddy-BI",
    version="0.1.0",
    description="面向运营商的智能 BI 工具 · 双受众 + 契约确认 + 双 LLM",
    lifespan=lifespan,
)

app.include_router(nlq_router)
app.include_router(contracts_router)

# CORS for Next.js dev server (http://localhost:3000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    """Liveness probe — returns 200 OK with JSON body."""
    return {"status": "ok", "version": app.version}
