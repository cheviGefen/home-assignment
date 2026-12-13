from __future__ import annotations

import pytest

from docker_lister import create_app
from docker_lister.docker_service import ContainerInfo, DockerUnavailableError


class FakeDockerService:
    """Stands in for the Docker engine in HTTP-layer tests."""

    def __init__(self, containers: list[ContainerInfo] | None = None, available: bool = True):
        self.containers = containers or []
        self.available = available

    def list_running_containers(self) -> list[ContainerInfo]:
        if not self.available:
            raise DockerUnavailableError("Docker engine is down")
        return self.containers


@pytest.fixture
def fake_docker() -> FakeDockerService:
    return FakeDockerService(
        containers=[
            ContainerInfo(id="a1b2c3", name="nginx-proxy", image="nginx:1.27", status="running"),
            ContainerInfo(id="d4e5f6", name="web-app", image="docker-lister", status="running"),
        ]
    )


@pytest.fixture
def client(fake_docker: FakeDockerService):
    app = create_app(docker_service=fake_docker)
    app.config.update(TESTING=True)
    return app.test_client()
