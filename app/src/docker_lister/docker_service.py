from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any, Protocol

import docker
import requests
from docker.errors import DockerException

logger = logging.getLogger(__name__)

DOCKER_TIMEOUT_SECONDS = 5

# The SDK raises DockerException for API errors, but a dropped connection to
# the socket surfaces as a plain requests exception, so both are caught.
_DOCKER_ERRORS = (DockerException, requests.exceptions.RequestException)


class DockerUnavailableError(RuntimeError):
    """The Docker engine could not be reached or did not answer."""


@dataclass(frozen=True)
class ContainerInfo:
    id: str
    name: str
    image: str
    status: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


class ContainerLister(Protocol):
    """What the HTTP layer needs; satisfied by DockerService and by test fakes."""

    def list_running_containers(self) -> list[ContainerInfo]: ...


class DockerService:
    """Lists containers through the Docker SDK.

    The client is created lazily, so the app starts (and /health answers) even
    when the Docker socket is not mounted.
    """

    def __init__(
        self,
        client_factory: Callable[..., Any] = docker.from_env,
    ) -> None:
        self._client_factory = client_factory
        self._client: Any | None = None

    def list_running_containers(self) -> list[ContainerInfo]:
        client = self._get_client()
        try:
            containers = client.containers.list()  # running containers only
        except _DOCKER_ERRORS as exc:
            logger.warning("Listing containers failed: %s", exc)
            raise DockerUnavailableError("Failed to list containers from Docker engine") from exc

        return sorted((self._to_info(c) for c in containers), key=lambda c: c.name)

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                self._client = self._client_factory(timeout=DOCKER_TIMEOUT_SECONDS)
            except _DOCKER_ERRORS as exc:
                logger.warning("Cannot connect to Docker engine: %s", exc)
                raise DockerUnavailableError(
                    "Cannot connect to Docker engine - is /var/run/docker.sock mounted?"
                ) from exc
        return self._client

    @staticmethod
    def _to_info(container: Any) -> ContainerInfo:
        return ContainerInfo(
            id=container.short_id,
            name=container.name,
            # Taken from the container's own config rather than container.image:
            # no extra API call, and it still works if the image was deleted.
            image=container.attrs.get("Config", {}).get("Image", ""),
            status=container.status,
        )
