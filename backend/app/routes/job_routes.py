from flask import Blueprint

from ..controllers import job_controller
from ..middleware.auth import login_required
from ..middleware.rate_limit import rate_limit

jobs_bp = Blueprint("jobs", __name__)
jobs_bp.post("/analyze")(
    login_required(rate_limit("job_analysis", "JOB_ANALYSIS_RATE_LIMIT")(job_controller.analyze_job))
)
