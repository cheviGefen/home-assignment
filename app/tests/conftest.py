from __future__ import annotations

import pytest

from docker_lister import create_app
from docker_lister.docker_service import ContainerInfo, DockerUnavailableError
from docker_lister.task_queue import TaskQueueUnavailableError


class FakeDockerService:
    """Stands in for the Docker engine in HTTP-layer tests."""

    def __init__(self, containers: list[ContainerInfo] | None = None, available: bool = True):
        self.containers = containers or []
        self.available = available

    def list_running_containers(self) -> list[ContainerInfo]:
        if not self.available:
            raise DockerUnavailableError("Docker engine is down")
        return self.containers


class FakeTaskQueue:
    """Stands in for RabbitMQ in HTTP-layer tests."""

    def __init__(self, available: bool = True):
        self.available = available
        self.published: list[str] = []

    def publish(self, task_id: str) -> None:
        if not self.available:
            raise TaskQueueUnavailableError("RabbitMQ is down")
        self.published.append(task_id)


@pytest.fixture
def fake_docker() -> FakeDockerService:
    return FakeDockerService(
        containers=[
            ContainerInfo(id="a1b2c3", name="nginx-proxy", image="nginx:1.27", status="running"),
            ContainerInfo(id="d4e5f6", name="web-app", image="docker-lister", status="running"),
        ]
    )


@pytest.fixture
def fake_queue() -> FakeTaskQueue:
    return FakeTaskQueue()


@pytest.fixture
def client(fake_docker: FakeDockerService, fake_queue: FakeTaskQueue):
    app = create_app(docker_service=fake_docker, task_queue=fake_queue)
    app.config.update(TESTING=True)
    return app.test_client()
