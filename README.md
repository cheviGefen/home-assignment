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
- [ ] Nginx image + `build-nginx` pipeline
- [ ] `integration-test` pipeline
- [ ] Kubernetes + RabbitMQ + KEDA
- [ ] Final documentation and demo script

## Code quality

Every commit runs through [pre-commit](https://pre-commit.com): ruff (Python lint and format), hadolint (Dockerfiles), yamllint and basic hygiene checks (no private keys, no large files, LF line endings).

```bash
pip install pre-commit
pre-commit install          # run automatically on every commit
pre-commit run --all-files  # run manually
```

Principles followed throughout: pinned versions for every image and package, no secrets in the repository (Jenkins credentials only), and every pipeline cleans up after itself.
