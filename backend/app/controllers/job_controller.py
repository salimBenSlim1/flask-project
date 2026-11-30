"""Job fit endpoint. Uploaded CVs are processed in memory and never persisted."""
import io

from flask import current_app, g, jsonify, request
from pypdf import PdfReader

from ..errors import BadRequest
from ..services import job_feed, jobs

SUPPORTED_JOB_REGIONS = {"anywhere", "usa", "canada", "europe", "apac", "latam"}


def _extract_cv(upload):
    if upload is None or not upload.filename:
        raise BadRequest("Attach a PDF CV in the 'cv' field.", code="cv_required")
    data = upload.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
    if not data.startswith(b"%PDF-"):
        raise BadRequest("That file isn't a PDF.", code="invalid_file")
    if len(data) > current_app.config["MAX_UPLOAD_MB"] * 1024 * 1024:
        raise BadRequest(f"The CV is too large. The limit is {current_app.config['MAX_UPLOAD_MB']} MB.", code="file_too_large")

    try:
        reader = PdfReader(io.BytesIO(data))
        if len(reader.pages) > current_app.config["MAX_PDF_PAGES"]:
            raise BadRequest("The CV has too many pages.", code="too_many_pages")
        cv_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except BadRequest:
        raise
    except Exception as exc:
        raise BadRequest("We couldn't read that PDF. Please try another file.", code="invalid_pdf") from exc

    cv_text = cv_text[:current_app.config["MAX_CV_TEXT_CHARS"]].strip()
    if len(cv_text) < 40:
        raise BadRequest("This PDF has too little extractable text. Scanned CVs aren't supported yet.", code="empty_cv")
    return cv_text, len(data)


def analyze_job():
    cv_text, size_bytes = _extract_cv(request.files.get("cv"))

    description = request.form.get("job_description", "").strip()
    if not description:
        raise BadRequest("Paste the job description.", code="job_description_required")
    if len(description) > current_app.config["MAX_JOB_DESCRIPTION_CHARS"]:
        raise BadRequest("The job description is too long.", code="job_description_too_long")

    current_app.logger.info("Job analysis requested user_id=%s cv_bytes=%s", g.current_user.id, size_bytes)
    return jsonify({"data": jobs.analyze(cv_text, description)}), 200


def recommend_jobs():
    cv_text, size_bytes = _extract_cv(request.files.get("cv"))
    query = request.form.get("query", "").strip()
    if len(query) == 1 or len(query) > current_app.config["MAX_JOB_SEARCH_QUERY_CHARS"]:
        raise BadRequest("Search terms must be 2 to 70 characters, or leave them blank.", code="invalid_job_query")
    geo = request.form.get("geo", "anywhere").strip().lower()
    if geo not in SUPPORTED_JOB_REGIONS:
        raise BadRequest("Choose one of the supported remote-work regions.", code="invalid_job_region")

    current_app.logger.info("Job recommendations requested user_id=%s cv_bytes=%s", g.current_user.id, size_bytes)
    listings = job_feed.search_jobs(query, geo)
    ratings = jobs.rank_jobs(cv_text, listings) if listings else []
    return jsonify({
        "data": {
            "source": "Jobicy",
            "jobs": ratings,
            "message": "Check the source listing for availability and the latest application details.",
        }
    }), 200
