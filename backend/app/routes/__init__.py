from .auth_routes import auth_bp
from .document_routes import documents_bp
from .job_routes import jobs_bp
from .post_routes import posts_bp


def register_blueprints(app):
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(posts_bp, url_prefix="/api/posts")
    app.register_blueprint(documents_bp, url_prefix="/api/documents")
    app.register_blueprint(jobs_bp, url_prefix="/api/jobs")
