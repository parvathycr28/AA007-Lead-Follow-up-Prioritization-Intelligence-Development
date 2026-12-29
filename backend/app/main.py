from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.leads import router as leads_router
from app.api.routes.v1.leads import router as p01_leads_router
from app.api.routes.v1.obligations import router as p01_obligations_router
from app.api.routes.v1.intake import router as p02_intake_router
from app.api.routes.v1.rep import router as p04_rep_router
from app.api.routes.v1.manager import router as p05_manager_router
from app.api.routes.v1.reporting import router as p06_reporting_router
from app.api.routes.v1.crm import router as p08_crm_router
from app.db.session import dispose_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application resources during startup and shutdown."""
    try:
        yield
    finally:
        dispose_engine()


app = FastAPI(
    title="AA007 - Lead Follow-up Prioritization Intelligence",
    description="Deterministic Agentic AI MVP for prioritizing sales lead follow-ups.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/assistant/health")
def health_check():
    return {
        "status": "healthy",
        "application": "AA007 Lead Follow-up Prioritization Intelligence",
        "version": "1.0.0",
    }


app.include_router(leads_router)
app.include_router(p01_leads_router)
app.include_router(p01_obligations_router)
app.include_router(p02_intake_router)
app.include_router(p04_rep_router)
app.include_router(p05_manager_router)
app.include_router(p06_reporting_router)
app.include_router(p08_crm_router)
