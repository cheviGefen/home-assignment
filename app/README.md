# docker-lister

A small Flask web app that talks to the local Docker engine and returns the list of running containers.
It also puts tasks on a RabbitMQ queue, for the worker in the Kubernetes part of the assignment.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/` , `/containers` | Running containers as JSON: `{"count": n, "containers": [{id, name, image, status}]}` |
| GET | `/request-info` | Echoes `remote_addr`, `X-Real-IP` and `X-Forwarded-For`, used to verify the Nginx proxy injects the client IP |
| GET | `/health` | Liveness check, does not depend on Docker |
| POST | `/tasks` | Puts a task on the RabbitMQ queue and answers **202** with its id once RabbitMQ has stored it |

If the Docker engine or RabbitMQ can't be reached, `/containers` or `/tasks` returns **HTTP 503** with a JSON error. The app never returns a stack trace or HTML error page.

## Design

```
src/docker_lister/
├── __init__.py        # create_app() – application factory, dependency injection
├── docker_service.py  # the only module that talks to the Docker SDK
├── task_queue.py      # the only module that talks to RabbitMQ
├── routes.py          # HTTP layer
└── errors.py          # JSON error handlers
```

All Docker access goes through `DockerService`, so the HTTP layer can be tested with a fake, and every Docker failure mode is translated into a single `DockerUnavailableError` in one place.
Likewise, all RabbitMQ access goes through `TaskQueue`: it connects only when a task arrives, waits for RabbitMQ's confirm, and turns every failure into `TaskQueueUnavailableError`.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `DOCKER_HOST` | `unix:///var/run/docker.sock` | Standard Docker SDK variable |
| `RABBITMQ_HOST` | none | RabbitMQ's AMQP host; without it, `/tasks` answers 503 |
| `RABBITMQ_USERNAME` | `guest` | RabbitMQ user |
| `RABBITMQ_PASSWORD` | `guest` | RabbitMQ password; in Kubernetes both come from a Secret |

## Development

```bash
cd app
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

ruff check . && ruff format --check .
pytest --cov
```

## Run with Docker

```bash
docker build -t docker-lister ./app

# The app runs as an unprivileged user, so it is given the socket's group
# instead of running as root. Find the socket's group id once:
SOCK_GID=$(docker run --rm -v /var/run/docker.sock:/var/run/docker.sock alpine stat -c %g /var/run/docker.sock)

docker run --rm -p 5000:5000 \
  -v /var/run/docker.sock:/var/run/docker.sock \
  --group-add "$SOCK_GID" \
  docker-lister

curl localhost:5000/containers
```

> **Security note:** access to the Docker socket is equivalent to root access on the host. In production this app should sit behind a read-only Docker API proxy (for example `tecnativa/docker-socket-proxy` with only `CONTAINERS=1` enabled) instead of mounting the socket directly.
