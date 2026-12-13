"""HTTP endpoints."""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify, request

from .docker_service import ContainerLister

bp = Blueprint("api", __name__)


def _container_lister() -> ContainerLister:
    return current_app.extensions["docker_service"]


@bp.get("/health")
def health() -> Response:
    """Liveness check. Deliberately does not call Docker, so a Docker outage
    is reported by /containers instead of getting the container restarted."""
    return jsonify(status="ok")


@bp.get("/")
@bp.get("/containers")
def list_containers() -> Response:
    containers = _container_lister().list_running_containers()
    return jsonify(count=len(containers), containers=[c.to_dict() for c in containers])


@bp.get("/request-info")
def request_info() -> Response:
    """Echo what the app sees about the caller.

    Behind the Nginx proxy, ``remote_addr`` is Nginx itself; the original
    client address is only visible through the headers Nginx injects.
    """
    return jsonify(
        remote_addr=request.remote_addr,
        x_real_ip=request.headers.get("X-Real-IP"),
        x_forwarded_for=request.headers.get("X-Forwarded-For"),
    )
