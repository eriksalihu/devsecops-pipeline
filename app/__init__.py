"""notes-api: a deliberately small Flask API used as the target of the security pipeline."""

from __future__ import annotations

import logging
import os
from typing import Any

from flask import Flask, Response, jsonify
from werkzeug.exceptions import HTTPException

from app.notes import bp as notes_bp
from app.notes import init_db

MAX_REQUEST_BYTES = 16 * 1024

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def create_app(config: dict[str, Any] | None = None) -> Flask:
    """Build the Flask app. Settings come from environment variables unless overridden."""
    app = Flask(__name__)
    app.config.update(
        DATABASE=os.environ.get("NOTES_DB_PATH", "notes.db"),
        API_KEY=os.environ.get("NOTES_API_KEY", ""),
        MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
    )
    if config:
        app.config.update(config)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if not app.config["API_KEY"]:
        app.logger.warning("NOTES_API_KEY is not set: write requests will be refused")

    init_db(app.config["DATABASE"])
    app.register_blueprint(notes_bp)

    @app.after_request
    def add_security_headers(response: Response) -> Response:
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException) -> tuple[Response, int]:
        """Return errors as JSON without stack traces or internal details."""
        return jsonify(error=error.name), error.code or 500

    @app.get("/health")
    def health() -> Response:
        return jsonify(status="ok")

    return app
