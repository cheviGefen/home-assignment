"""Flask web app that lists the containers running on the local Docker engine."""

from __future__ import annotations

import logging

from flask import Flask

from .docker_service import ContainerLister, DockerService
from .errors import register_error_handlers
from .routes import bp

__all__ = ["create_app"]

LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def create_app(docker_service: ContainerLister | None = None) -> Flask:
    logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)

    app = Flask(__name__)
    app.json.sort_keys = False
    app.extensions["docker_service"] = docker_service or DockerService()

    app.register_blueprint(bp)
    register_error_handlers(app)
    return app
