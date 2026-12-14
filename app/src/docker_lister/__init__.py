"""Flask web app that lists the containers running on the local Docker engine,
and queues tasks for the worker."""

from __future__ import annotations

import logging

from flask import Flask

from .docker_service import ContainerLister, DockerService
from .errors import register_error_handlers
from .routes import bp
from .task_queue import TaskPublisher, TaskQueue

__all__ = ["create_app"]

LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def create_app(
    docker_service: ContainerLister | None = None,
    task_queue: TaskPublisher | None = None,
) -> Flask:
    logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)
    # pika logs about ten INFO lines for every connection; keep its warnings only.
    logging.getLogger("pika").setLevel(logging.WARNING)

    app = Flask(__name__)
    app.json.sort_keys = False
    app.extensions["docker_service"] = docker_service or DockerService()
    app.extensions["task_queue"] = task_queue or TaskQueue.from_env()

    app.register_blueprint(bp)
    register_error_handlers(app)
    return app
