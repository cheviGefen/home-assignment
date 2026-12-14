# Docker Lister: a DevOps home assignment

A small Flask app that lists the containers running on its Docker engine, taken through a complete DevOps flow: Jenkins pipelines, all defined as code, test it, build it and publish it with an Nginx reverse proxy; an integration test runs the two together; and a Kubernetes cluster scales it up and down with KEDA.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![Jenkins](https://img.shields.io/badge/Jenkins-Job_DSL-D24939?logo=jenkins&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Hub-2496ED?logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-1.30-009639?logo=nginx&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-1.37_on_kind-326CE5?logo=kubernetes&logoColor=white)
![KEDA](https://img.shields.io/badge/KEDA-2.21-0054A6)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-4.4-FF6600?logo=rabbitmq&logoColor=white)

## Contents

- [The assignment, part by part](#the-assignment-part-by-part)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Parts 1–3: Jenkins](#parts-13-jenkins)
- [Part 4: Kubernetes and KEDA](#part-4-kubernetes-and-keda)
- [Design decisions](#design-decisions)
- [Security](#security)
- [Code quality](#code-quality)
- [Repository layout](#repository-layout)

## The assignment, part by part

| # | The assignment asks for | Where | Proven by |
|---|---|---|---|
| 1 | A pipeline that pulls the code from GitHub, builds a Flask app that lists the running containers and pushes it to Docker Hub | [`app/`](app/), [`build-app`](jenkins/pipelines/build-app.Jenkinsfile) | Lint and 28 unit tests (100% coverage) before the build; the image [`chevihome/docker-lister`](https://hub.docker.com/r/chevihome/docker-lister) |
| 2 | A job that turns the default Nginx image into a reverse proxy to the app, injecting the client's IP header, and pushes it | [`nginx/`](nginx/), [`build-nginx`](jenkins/pipelines/build-nginx.Jenkinsfile) | `nginx -T` validates the config and shows the proxy rule; the image [`chevihome/nginx-proxy`](https://hub.docker.com/r/chevihome/nginx-proxy) |
| 3 | A job that runs both containers, exposes Nginx on this machine only, sends a request and succeeds | [`integration-test`](jenkins/pipelines/integration-test.Jenkinsfile) | Four checks, [listed below](#the-pipelines) |
| 4 | A Kubernetes cluster with the app, a third-party queue and KEDA scaling both up and down | [`k8s/`](k8s/), [`scripts/`](scripts/) | [`k8s-load.ps1`](scripts/k8s-load.ps1): the worker goes 0 → 5 → 0 pods, the app 1 → 3 → 1 |
| | Every Jenkins job written in a Job DSL groovy file | [`jenkins/jobs.groovy`](jenkins/jobs.groovy) | The seed job creates all three jobs; none is made by hand |

## Architecture

**Parts 1–3:** Jenkins runs in a container and drives this machine's Docker engine through its socket.

```mermaid
flowchart LR
    GH[GitHub<br>this repository] -->|seed-job runs<br>jobs.groovy| J[Jenkins]
    J --> BA[build-app<br>test, build, push]
    J --> BN[build-nginx<br>build, check, push]
    J --> IT[integration-test]
    BA --> DH[(Docker Hub)]
    BN --> DH
    DH -->|pull| IT
    IT --> N[Nginx<br>127.0.0.1:8081] -->|X-Real-IP<br>X-Forwarded-For| A[App] --> D[Docker engine]
```

**Part 4:** a local kind cluster, where the app puts tasks on a RabbitMQ queue for a worker, and KEDA sets the number of pods of both.

```mermaid
flowchart LR
    L[k8s-load.ps1] -->|POST /tasks<br>100 tasks| APP[app<br>1 – 3 pods]
    APP -->|AMQP| Q[(RabbitMQ<br>queue: tasks)]
    Q --> W[worker<br>0 – 5 pods]
    W -->|GET /containers| APP
    L -->|GET /request-info<br>for 60 seconds| APP
    APP --> D[Docker engine]
    K{{KEDA}} -.->|queue length| W
    K -.->|CPU| APP
```

## Prerequisites

| For | Needs |
|---|---|
| Everything | Windows with [Docker Desktop](https://www.docker.com/products/docker-desktop/) (WSL 2), Git |
| Parts 1–3 | A Docker Hub account and access token (Read & Write); a GitHub fine-grained token with read-only access to this repository |
| Part 4 | [kind](https://kind.sigs.k8s.io) 0.33, kubectl and [Helm](https://helm.sh) 4; about 2 GB of memory for Docker |

## Parts 1–3: Jenkins

### Set up Jenkins (once)

The [Jenkins image](jenkins/Dockerfile) adds the Docker CLI and the four plugins the jobs need (Job DSL, Pipeline, Git, Credentials Binding) to the official LTS image.

```powershell
docker build -t jenkins-docker ./jenkins
docker run -d --name jenkins -p 127.0.0.1:8080:8080 `
  -v jenkins_home:/var/jenkins_home `
  -v /var/run/docker.sock:/var/run/docker.sock --group-add 0 `
  jenkins-docker
```

`--group-add 0` lets the unprivileged `jenkins` user use the Docker socket, which belongs to group 0 on Docker Desktop. The `jenkins_home` volume keeps jobs, builds and credentials when the container is recreated.

1. **Unlock** <http://localhost:8080> with the password from `docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword`, and finish the setup wizard.
2. **Add two credentials** (*Manage Jenkins → Credentials → Global*), both of kind *Username with password*:

   | ID | Username | Password |
   |---|---|---|
   | `dockerhub` | Docker Hub user | Docker Hub access token |
   | `github` | GitHub user | GitHub fine-grained token |

3. **Create `seed-job`**, the only job made by hand: a *Freestyle project* with
   - *Source Code Management*: Git, `https://github.com/cheviGefen/home-assignment.git`, credentials `github`, branch `*/main`
   - *Build Steps*: *Process Job DSLs*, *Look on Filesystem*, `jenkins/jobs.groovy`
4. **Run `seed-job`.** It runs outside the Groovy sandbox, so Jenkins asks an administrator to approve the script once: *Manage Jenkins → In-process Script Approval → Approve*, then run `seed-job` again. It creates the three jobs below. A changed `jobs.groovy` needs approval again.

### The pipelines

Run them in this order: `integration-test` tests the images the other two pushed.

| Job | Stages | Afterwards |
|---|---|---|
| [`build-app`](jenkins/pipelines/build-app.Jenkinsfile) | **Test**: `ruff check`, `ruff format --check` and `pytest --cov`, in the same Python image the app runs on → **Build**: tags `:<build number>` and `:latest` → **Push** | Removes the test container and the local images, logs out of Docker Hub |
| [`build-nginx`](jenkins/pipelines/build-nginx.Jenkinsfile) | **Build** → **Test**: `nginx -T` loads the config and must show `proxy_pass http://app:5000` and the `X-Real-IP` and `X-Forwarded-For` headers → **Push** | Removes the local images, logs out |
| [`integration-test`](jenkins/pipelines/integration-test.Jenkinsfile) | **Pull** both `:latest` images → **Run** them on a private network: the app with no published port, Nginx on `127.0.0.1:8081` → **Verify** | Removes the containers, the network and the images |

`integration-test` passes only if all four checks pass:

1. Nginx is published on `127.0.0.1` only, not on every network interface.
2. `/health` answers through Nginx.
3. `/containers` lists the containers on this machine, this run's Nginx among them.
4. `/request-info` shows the `X-Real-IP` header that Nginx added.

### The app and the proxy

| Endpoint | Returns |
|---|---|
| `/`, `/containers` | The running containers: `{"count": n, "containers": [{id, name, image, status}]}` |
| `/request-info` | The client address as the app sees it, with `X-Real-IP` and `X-Forwarded-For` |
| `/health` | `{"status": "ok"}`, without asking Docker |
| `POST /tasks` | Puts a task on the RabbitMQ queue for the worker: 202 with its id once RabbitMQ has stored it, 503 where there is no queue (Compose, `integration-test`) |

The [proxy](nginx/default.conf) replaces the default server of `nginx:1.30.9-alpine`. It forwards every request to `http://app:5000` and tells the app who the client is, since otherwise every request reaches the app from Nginx's own address:

```nginx
proxy_set_header X-Real-IP       $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

To try both without Jenkins, built from the local code ([`compose.yaml`](compose.yaml)):

```powershell
docker compose up -d --build
curl.exe http://localhost:8000/request-info
docker compose down
```

More on the app, its design and tests: [`app/README.md`](app/README.md).

## Part 4: Kubernetes and KEDA

A local [kind](https://kind.sigs.k8s.io) cluster runs the app, RabbitMQ and a worker. The app puts tasks on a RabbitMQ queue and the worker takes them off it; KEDA decides how many pods each of them runs:

| Deployment | Scaled by KEDA on | Pods |
|---|---|---|
| `worker` | Tasks waiting in the queue: one pod per 10 tasks, checked every 60 seconds | 0 – 5 |
| `docker-lister` (the app) | CPU: 50% of its request on average, measured by metrics-server | 1 – 3 |

RabbitMQ is the third-party queue. The app publishes each task over AMQP and answers 202 once RabbitMQ has stored it. The worker is a short shell loop around `rabbitmqadmin`, RabbitMQ's own command-line tool, so it needs no image of its own: each task asks the app which containers are running.

The assignment asks for KEDA on "both containers": here, the app and the worker. RabbitMQ itself is not scaled, since more RabbitMQ pods without a RabbitMQ cluster would be separate brokers, each with a queue of its own.

```powershell
.\scripts\k8s-up.ps1        # cluster, Secret, metrics-server and KEDA (Helm), manifests
.\scripts\k8s-load.ps1      # tasks through POST /tasks, requests for the app; prints the pods until they are back down
kind delete cluster --name docker-lister
```

A run of `k8s-load.ps1` (some rows left out):

```text
 time  queue  workers  app pods  app CPU (target 50%)
  10s    100        0         1       2%
  37s    100        0         1     286%
  49s     99        2         1     178%
  65s     79        5         3     178%
 108s      9        5         3      99%
 118s      0        3         3      80%
 136s      0        1         3      16%
 151s      0        0         1       4%
== Back down: no workers, one app pod
```

From this machine only: the app at <http://localhost:8090/containers>, the RabbitMQ web UI at <http://localhost:15672> (user `docker-lister`; `k8s-up.ps1` creates a random password in the `rabbitmq-credentials` Secret and prints how to read it).

| File | Contents |
|---|---|
| [`k8s/kind-config.yaml`](k8s/kind-config.yaml) | One-node cluster: ports 8090 and 15672 on localhost, and this machine's Docker socket |
| [`k8s/rabbitmq.yaml`](k8s/rabbitmq.yaml) | RabbitMQ with its web UI, as a StatefulSet with its own disk; creates the `tasks` queue, a quorum queue, if it is missing; AMQP for the app, inside the cluster only |
| [`k8s/app.yaml`](k8s/app.yaml) | The app (`chevihome/docker-lister:N`), with the Docker socket mounted, and RabbitMQ's address and user for `POST /tasks` |
| [`k8s/worker.yaml`](k8s/worker.yaml) | The worker |
| [`k8s/keda.yaml`](k8s/keda.yaml) | The two KEDA rules (ScaledObjects), and the RabbitMQ user KEDA reads the queue with |
| [`k8s/helm/`](k8s/helm/) | Helm values for metrics-server |

Known limits, fine for a local demo:

- The app mounts the Docker socket, which gives full access to Docker on this machine (see [Security](#security)).
- `rabbitmqadmin` reads the queue through the HTTP API, which RabbitMQ marks as suitable for development and tests only. A task leaves the queue as it is taken, so a worker stopped mid-task loses it; a production worker would use AMQP and acknowledge each task when done.
- RabbitMQ runs as one node. Its tasks survive a pod restart, not `kind delete cluster`; production would run three nodes, for example with the RabbitMQ Cluster Operator.
- The app opens a short AMQP connection for every task: simple and safe with gunicorn's threads, but a busy app would keep one connection per process.

## Design decisions

- **Everything is code.** Jobs ([Job DSL](jenkins/jobs.groovy)), pipelines (Jenkinsfiles), images, the cluster, its Helm values and manifests all live in this repository. The only things made by hand are Jenkins' first setup, its two credentials and the seed job.
- **Test before building, and test what was published.** `build-app` lints and tests before it builds; `integration-test` pulls the images from Docker Hub instead of using local ones.
- **Every image is tagged twice**, with the build number (traceable to a Jenkins run) and with `latest`.
- **Nothing is left behind.** Each pipeline removes its containers, networks, images and Docker Hub login in a `post { always }` block, pass or fail.
- **Jenkins uses this machine's Docker engine** through the socket rather than Docker-in-Docker: simpler and faster, at the cost covered under [Security](#security). Because that engine cannot see the Jenkins workspace, `build-app` copies the code into its test container.
- **Every version is pinned**: images by tag (the kind node by digest), Python packages, Helm charts and pre-commit hooks, so a rebuild gives the same result.
- **The app fails clearly.** If Docker or RabbitMQ cannot be reached, `/containers` or `/tasks` returns HTTP 503 with a JSON error, never a stack trace; `/health` depends on neither, so Kubernetes does not restart the app because of them.
- **A task is never lost on its way in.** `POST /tasks` answers 202 only once RabbitMQ confirms it stored the task (publisher confirms, a persistent message, `mandatory` so a task with no queue is an error, not dropped). The app connects only when a task arrives, so it also runs where there is no RabbitMQ, as in Compose and `integration-test`.
- **Two kinds of scaling.** The app scales on CPU, which Kubernetes could do alone; the worker shows what only KEDA adds: scaling on queue length, down to zero pods.

## Security

- **No secrets in the repository.** The Docker Hub and GitHub tokens exist only as Jenkins credentials; the RabbitMQ password is created at random into a Kubernetes Secret. Pipelines log in with `--password-stdin` and log out when done.
- **Least privilege.** The Docker Hub token can read and write but not delete; the GitHub token is fine-grained and read-only.
- **This machine only.** Nginx in `integration-test` (127.0.0.1:8081, checked by the pipeline), Compose (8000), Jenkins (8080) and the cluster (8090, 15672) listen on 127.0.0.1, not on the network. RabbitMQ's AMQP port has no address outside the cluster.
- **No root in the app.** It runs as user 10001 and gets the Docker socket through its group.
- **The Docker socket is root access** to the machine that runs it, for Jenkins and for the app alike. That is acceptable on a local demo machine; in production the app would sit behind a read-only Docker API proxy such as [`tecnativa/docker-socket-proxy`](https://github.com/Tecnativa/docker-socket-proxy), and builds would run on dedicated agents.

## Code quality

The repository is checked with [pre-commit](https://pre-commit.com): ruff (Python lint and format), hadolint (Dockerfiles), yamllint and basic hygiene checks (no private keys, no large files, LF line endings). All hooks pass on the whole repository.

```bash
pip install pre-commit
pre-commit install          # run automatically on every commit
pre-commit run --all-files  # run manually
```

## Repository layout

```text
├── app/                 Flask app, its tests and Dockerfile
├── nginx/               Reverse proxy: Dockerfile and default.conf
├── jenkins/
│   ├── Dockerfile       Jenkins LTS with the Docker CLI and the plugins the jobs need
│   ├── jobs.groovy      Job DSL: defines every job
│   └── pipelines/       One Jenkinsfile per job
├── k8s/                 kind cluster config, manifests, KEDA rules, Helm values
├── scripts/             k8s-up.ps1 and k8s-load.ps1
└── compose.yaml         The app behind Nginx, locally, without Jenkins
```
