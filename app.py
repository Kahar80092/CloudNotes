from pathlib import Path

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from config import settings
from extensions import csrf, db, login
from models import User


@login.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id)) if user_id.isdecimal() else None


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_mapping(settings())
    app.config.update(overrides or {})
    if app.config["STORAGE_PROVIDER"] not in {"local", "s3"}:
        raise ValueError("STORAGE_PROVIDER must be local or s3.")
    if app.config["TRUST_PROXY_PROTO"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///") and not app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:////"):
        Path(app.instance_path).mkdir(exist_ok=True)
    db.init_app(app)
    login.init_app(app)
    csrf.init_app(app)

    from routes.auth import bp as auth
    from routes.main import bp as main
    from routes.notes import bp as notes
    from services.maintenance import register_commands

    for blueprint in (main, auth, notes):
        app.register_blueprint(blueprint)
    register_commands(app)

    for code in (400, 403, 404, 413, 500):
        app.register_error_handler(code, render_error)
    app.register_error_handler(CSRFError, render_error)

    @app.after_request
    def set_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    with app.app_context():
        db.create_all()
    return app


def render_error(error):
    if error.code == 500:
        db.session.rollback()
    messages = {
        400: ("Request expired or invalid", "Reload the form and try again."),
        403: ("Access denied", "Only the owner can change this note."),
        404: ("Page not found", "The page may have moved or the note may have been deleted."),
        413: ("File is too large", "Choose a PDF within the upload limit and try again."),
        500: ("Something went wrong", "Please try again in a moment."),
    }
    title, message = messages[error.code]
    template = f"{error.code}.html" if error.code in (404, 500) else "error.html"
    return render_template(template, title=title, message=message, code=error.code), error.code
