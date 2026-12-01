from fastapi import APIRouter

from repo_inspector.schemas.report import ProjectReport
from repo_inspector.services.sample import load_sample_report

router = APIRouter(prefix="/api/v1", tags=["sample"])


@router.get("/sample-report", response_model=ProjectReport)
def sample_report() -> ProjectReport:
    """A bundled report, so demos and offline tools work without GitHub."""
    return load_sample_report()
