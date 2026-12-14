# DevOps Home Assignment

Jenkins (Job DSL) pipelines that build, publish and test two Docker images, plus a Kubernetes cluster that autoscales with KEDA.

```
GitHub ──► Jenkins seed job (Job DSL) creates:
             ├─ build-app        Flask app image     ──► Docker Hub
             ├─ build-nginx      Nginx reverse proxy ──► Docker Hub
             └─ integration-test runs both, verifies the request end to end
Kubernetes: app + RabbitMQ + KEDA (event-driven scale up / down)
```

## Repository layout

| Path | Contents |
|---|---|
| [`app/`](app/) | Flask app that lists the containers running on the local Docker engine |
| `nginx/` | Nginx reverse proxy that injects the client IP header |
| `jenkins/` | Job DSL seed script and one Jenkinsfile per job |
| `k8s/` | Cluster config, Helm values, manifests and KEDA scalers |
| `scripts/` | Demo and load-test helpers |

## Progress

- [x] Repository skeleton and quality tooling
- [x] Flask app, tests, Dockerfile
- [x] Job DSL seed + `build-app` pipeline
- [x] Nginx image + `build-nginx` pipeline
- [x] `integration-test` pipeline
- [x] Kubernetes + RabbitMQ + KEDA
- [ ] Final documentation and demo script

## Kubernetes

A local [kind](https://kind.sigs.k8s.io) cluster runs the app, RabbitMQ and a worker. KEDA decides how many pods the app and the worker run:

```
k8s-load.ps1 ──tasks──► RabbitMQ queue "tasks" ──► worker ──GET /containers──► app ──► Docker
             ──requests: GET /request-info──────────────────────────────────► app
```

| Deployment | Scaled by KEDA on | Pods |
|---|---|---|
| `worker` | tasks waiting in the queue: one pod per 10 tasks, checked every 60 seconds | 0 – 5 |
| `docker-lister` (the app) | CPU, 50% of its request on average (measured by metrics-server) | 1 – 3 |

RabbitMQ is the third-party queue; it is not scaled. The worker is a short shell loop around `rabbitmqadmin`, RabbitMQ's own command-line tool, so it needs no image of its own: each task asks the app which containers are running.

| File | Contents |
|---|---|
| `k8s/kind-config.yaml` | One-node cluster: ports 8090 and 15672 on localhost, and this machine's Docker socket |
| `k8s/rabbitmq.yaml` | RabbitMQ with its web UI; creates the `tasks` queue at every start |
| `k8s/app.yaml` | The app (`chevihome/docker-lister:1`), with the Docker socket mounted |
| `k8s/worker.yaml` | The worker |
| `k8s/keda.yaml` | The two KEDA rules (ScaledObjects), and the RabbitMQ user KEDA reads the queue with |
| `k8s/helm/` | Helm values for metrics-server |

```powershell
.\scripts\k8s-up.ps1        # cluster, Secret, metrics-server and KEDA (Helm), manifests
.\scripts\k8s-load.ps1      # tasks for the worker, requests for the app; prints the pods until they are back down
kind delete cluster --name docker-lister
```

From this machine only: the app at <http://localhost:8090/containers>, the RabbitMQ web UI at <http://localhost:15672> (user `docker-lister`; `k8s-up.ps1` creates a random password in the `rabbitmq-credentials` Secret and prints how to read it).

Known limits, fine for a local demo:

- The app mounts the Docker socket, which gives full access to Docker on this machine (see the security note in [`app/README.md`](app/README.md)).
- `rabbitmqadmin` reads the queue through the HTTP API, which RabbitMQ marks as suitable for development and tests only. A task leaves the queue as it is taken, so a worker stopped mid-task loses it; a production worker would use AMQP and acknowledge each task when done.
- RabbitMQ keeps no data on disk: a restart loses the tasks waiting in the queue.

The cluster uses about 2 GB of memory in Docker. Stop Jenkins while it runs on a small machine.

## Code quality

Every commit runs through [pre-commit](https://pre-commit.com): ruff (Python lint and format), hadolint (Dockerfiles), yamllint and basic hygiene checks (no private keys, no large files, LF line endings).

```bash
pip install pre-commit
pre-commit install          # run automatically on every commit
pre-commit run --all-files  # run manually
```

Principles followed throughout: pinned versions for every image and package, no secrets in the repository (Jenkins credentials only), and every pipeline cleans up after itself.
