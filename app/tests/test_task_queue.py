from __future__ import annotations

import socket
from unittest.mock import MagicMock

import pika
import pytest
from pika.exceptions import AMQPConnectionError, UnroutableError

from docker_lister.task_queue import (
    QUEUE_NAME,
    RABBITMQ_TIMEOUT_SECONDS,
    TaskQueue,
    TaskQueueUnavailableError,
)


def _queue_with(
    connection_error=None, publish_error=None
) -> tuple[TaskQueue, MagicMock, MagicMock]:
    connection = MagicMock()
    if publish_error:
        connection.channel.return_value.basic_publish.side_effect = publish_error
    factory = MagicMock(side_effect=connection_error, return_value=connection)
    queue = TaskQueue("rabbitmq", "user", "secret", connection_factory=factory)
    return queue, factory, connection


def test_publishes_a_persistent_task_with_confirms():
    queue, _, connection = _queue_with()

    queue.publish("task-1")

    channel = connection.channel.return_value
    # Confirms must be on before publishing, or RabbitMQ never says it stored the task.
    assert [call[0] for call in channel.mock_calls] == ["confirm_delivery", "basic_publish"]
    publish = channel.basic_publish.call_args.kwargs
    assert publish["exchange"] == ""
    assert publish["routing_key"] == QUEUE_NAME
    assert publish["body"] == b"task-1"
    assert publish["mandatory"] is True
    assert publish["properties"].delivery_mode == pika.DeliveryMode.Persistent
    assert publish["properties"].message_id == "task-1"
    connection.close.assert_called_once_with()


def test_connects_with_the_configured_host_and_timeouts():
    queue, factory, _ = _queue_with()

    queue.publish("task-1")

    parameters = factory.call_args.args[0]
    assert parameters.host == "rabbitmq"
    assert parameters.credentials.username == "user"
    assert parameters.socket_timeout == RABBITMQ_TIMEOUT_SECONDS
    assert parameters.blocked_connection_timeout == RABBITMQ_TIMEOUT_SECONDS


def test_without_a_host_it_never_connects(monkeypatch):
    monkeypatch.delenv("RABBITMQ_HOST", raising=False)
    queue = TaskQueue.from_env()

    with pytest.raises(TaskQueueUnavailableError, match="RABBITMQ_HOST"):
        queue.publish("task-1")


@pytest.mark.parametrize(
    "error",
    [AMQPConnectionError("refused"), socket.gaierror(11001, "getaddrinfo failed")],
)
def test_connection_failure_raises_domain_error(error):
    queue, _, _ = _queue_with(connection_error=error)

    with pytest.raises(TaskQueueUnavailableError):
        queue.publish("task-1")


def test_unroutable_task_raises_and_still_closes_the_connection():
    queue, _, connection = _queue_with(publish_error=UnroutableError([]))

    with pytest.raises(TaskQueueUnavailableError):
        queue.publish("task-1")

    connection.close.assert_called_once_with()
