from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import requests
from docker.errors import DockerException

from docker_lister.docker_service import (
    DOCKER_TIMEOUT_SECONDS,
    ContainerInfo,
    DockerService,
    DockerUnavailableError,
)


def _sdk_container(name: str, image: str = "img:1", short_id: str = "abc123") -> MagicMock:
    container = MagicMock()
    container.short_id = short_id
    container.name = name
    container.status = "running"
    container.attrs = {"Config": {"Image": image}}
    return container


def _service_with(containers=None, list_error=None) -> tuple[DockerService, MagicMock]:
    sdk_client = MagicMock()
    if list_error:
        sdk_client.containers.list.side_effect = list_error
    else:
        sdk_client.containers.list.return_value = containers or []
    factory = MagicMock(return_value=sdk_client)
    return DockerService(client_factory=factory), factory


def test_maps_sdk_containers_and_sorts_by_name():
    service, _ = _service_with([_sdk_container("web", "app:2", "111"), _sdk_container("db")])

    result = service.list_running_containers()

    assert result == [
        ContainerInfo(id="abc123", name="db", image="img:1", status="running"),
        ContainerInfo(id="111", name="web", image="app:2", status="running"),
    ]


def test_missing_image_config_does_not_crash():
    container = _sdk_container("web")
    container.attrs = {}
    service, _ = _service_with([container])

    assert service.list_running_containers()[0].image == ""


def test_client_is_created_lazily_once_with_timeout():
    service, factory = _service_with()
    factory.assert_not_called()

    service.list_running_containers()
    service.list_running_containers()

    factory.assert_called_once_with(timeout=DOCKER_TIMEOUT_SECONDS)


@pytest.mark.parametrize(
    "error",
    [DockerException("boom"), requests.exceptions.ConnectionError("socket closed")],
)
def test_connection_failure_raises_domain_error(error):
    factory = MagicMock(side_effect=error)
    service = DockerService(client_factory=factory)

    with pytest.raises(DockerUnavailableError, match=r"docker\.sock"):
        service.list_running_containers()


@pytest.mark.parametrize(
    "error",
    [DockerException("api error"), requests.exceptions.ConnectionError("socket closed")],
)
def test_listing_failure_raises_domain_error(error):
    service, _ = _service_with(list_error=error)

    with pytest.raises(DockerUnavailableError):
        service.list_running_containers()
