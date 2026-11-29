"""Job fit endpoint. Uploaded CVs are processed in memory and never persisted."""
import io

from flask import current_app, g, jsonify, request
from pypdf import PdfReader

from ..errors import BadRequest
from ..services import jobs


def analyze_job():
    upload = request.files.get("cv")
    if upload is None or not upload.filename:
        raise BadRequest("Attach a PDF CV in the 'cv' field.", code="cv_required")
    data = upload.read(current_app.config["MAX_CONTENT_LENGTH"] + 1)
    if not data.startswith(b"%PDF-"):
        raise BadRequest("That file isn't a PDF.", code="invalid_file")
    if len(data) > current_app.config["MAX_UPLOAD_MB"] * 1024 * 1024:
        raise BadRequest(f"The CV is too large. The limit is {current_app.config['MAX_UPLOAD_MB']} MB.", code="file_too_large")

    description = request.form.get("job_description", "").strip()
    if not description:
        raise BadRequest("Paste the job description.", code="job_description_required")
    if len(description) > current_app.config["MAX_JOB_DESCRIPTION_CHARS"]:
        raise BadRequest("The job description is too long.", code="job_description_too_long")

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

    current_app.logger.info("Job analysis requested user_id=%s cv_bytes=%s", g.current_user.id, len(data))
    return jsonify({"data": jobs.analyze(cv_text, description)}), 200
