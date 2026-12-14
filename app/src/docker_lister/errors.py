"""JSON error responses: clients of an API should never get an HTML error page."""

from __future__ import annotations

import logging

from flask import Flask, Response, jsonify
from werkzeug.exceptions import HTTPException

from .docker_service import DockerUnavailableError
from .task_queue import TaskQueueUnavailableError

logger = logging.getLogger(__name__)


def _error(code: int, error: str, message: str) -> tuple[Response, int]:
    return jsonify(error=error, message=message), code


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(DockerUnavailableError)
    def docker_unavailable(exc: DockerUnavailableError) -> tuple[Response, int]:
        return _error(503, "docker_unavailable", str(exc))

    @app.errorhandler(TaskQueueUnavailableError)
    def queue_unavailable(exc: TaskQueueUnavailableError) -> tuple[Response, int]:
        return _error(503, "queue_unavailable", str(exc))

    @app.errorhandler(HTTPException)
    def http_error(exc: HTTPException) -> tuple[Response, int]:
        code = exc.code or 500
        return _error(code, (exc.name or "error").lower().replace(" ", "_"), exc.description or "")

    @app.errorhandler(Exception)
    def unexpected_error(exc: Exception) -> tuple[Response, int]:
        # Full details go to the log; the client gets no stack trace.
        logger.exception("Unhandled error")
        return _error(500, "internal_error", "An unexpected error occurred")
