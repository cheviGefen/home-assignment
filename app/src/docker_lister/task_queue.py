"""Puts tasks on the RabbitMQ queue that the worker takes them from."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any, Protocol

import pika
from pika.exceptions import AMQPError

logger = logging.getLogger(__name__)

QUEUE_NAME = "tasks"
RABBITMQ_TIMEOUT_SECONDS = 5

# pika raises AMQPError for what RabbitMQ refuses, but a host name that does
# not resolve surfaces as a plain socket error (OSError), so both are caught.
_RABBITMQ_ERRORS = (AMQPError, OSError)


class TaskQueueUnavailableError(RuntimeError):
    """No queue is configured, RabbitMQ could not be reached, or it did not store the task."""


class TaskPublisher(Protocol):
    """What the HTTP layer needs; satisfied by TaskQueue and by test fakes."""

    def publish(self, task_id: str) -> None: ...


class TaskQueue:
    """Publishes tasks over AMQP, RabbitMQ's own protocol.

    Connects only when a task is published, so the app starts (and /health
    answers) where there is no RabbitMQ, as with Compose and the integration test.
    One short connection per task: simple, and safe with gunicorn's threads.
    """

    def __init__(
        self,
        host: str | None,
        username: str = "guest",
        password: str = "guest",
        queue: str = QUEUE_NAME,
        connection_factory: Callable[..., Any] = pika.BlockingConnection,
    ) -> None:
        self._host = host
        self._credentials = pika.PlainCredentials(username, password)
        self._queue = queue
        self._connection_factory = connection_factory

    @classmethod
    def from_env(cls) -> TaskQueue:
        """Reads RABBITMQ_HOST, RABBITMQ_USERNAME and RABBITMQ_PASSWORD; no host, no queue."""
        return cls(
            host=os.environ.get("RABBITMQ_HOST"),
            username=os.environ.get("RABBITMQ_USERNAME", "guest"),
            password=os.environ.get("RABBITMQ_PASSWORD", "guest"),
        )

    def publish(self, task_id: str) -> None:
        if not self._host:
            raise TaskQueueUnavailableError("No task queue is configured: RABBITMQ_HOST is not set")

        parameters = pika.ConnectionParameters(
            host=self._host,
            credentials=self._credentials,
            socket_timeout=RABBITMQ_TIMEOUT_SECONDS,
            # Give up instead of hanging if RabbitMQ stops accepting messages (low memory or disk).
            blocked_connection_timeout=RABBITMQ_TIMEOUT_SECONDS,
        )
        try:
            connection = self._connection_factory(parameters)
            try:
                channel = connection.channel()
                # With confirms, basic_publish returns only once RabbitMQ has stored the task.
                channel.confirm_delivery()
                channel.basic_publish(
                    exchange="",  # the default exchange: routes to the queue named by the key
                    routing_key=self._queue,
                    body=task_id.encode(),
                    properties=pika.BasicProperties(
                        delivery_mode=pika.DeliveryMode.Persistent,
                        message_id=task_id,
                    ),
                    mandatory=True,  # an error if no queue takes it, instead of dropping it
                )
            finally:
                connection.close()
        except _RABBITMQ_ERRORS as exc:
            logger.warning("Queueing task %s failed: %r", task_id, exc)
            raise TaskQueueUnavailableError("Failed to put the task on the queue") from exc

        logger.info("Task %s queued", task_id)
