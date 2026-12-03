# Part 1: The application and the Dockerfile

**Project:** Inter-Urban Traffic Monitor (Group 5, CI/CD + Kubernetes)
**Author of this part:** Demani Daniella Sheryl, BTech 3 CSE Direct Entry Cloud
**Branch / pull request:** `feature/app-dockerfile`

## 1. Objective

The technical focus of our project is **High Availability**: we must simulate a crash and show Kubernetes "self-heal" the pod, using **liveness and readiness probes**.

My part was to build what the other parts depend on:

1. a small application that exposes the health checks that Kubernetes needs, and a way to make it fail on purpose;
2. unit tests, which the pipeline will run in its `test` job;
3. an optimized `Dockerfile`, which the pipeline will use in its `build` and `push` jobs.

## 2. Analysis

| Need | Consequence for the application |
|---|---|
| The liveness probe must detect a crashed application | An endpoint `/health` that answers 200 when the app is fine and an error when it is not |
| The readiness probe must keep traffic away from a pod that is not ready | An endpoint `/ready` that answers 503 while the app starts or when it is unhealthy |
| We must be able to simulate a failure during the demo | An endpoint `POST /crash` that puts the application in an unhealthy state |
| The CI pipeline needs a test job | Automated unit tests |
| Internet and server costs are real factors in Cameroon | A small image, based on alpine, with a cached dependency layer |

The business subject is the traffic state of the roads between Cameroonian cities, so the application is a small REST API that gives the congestion level of each road segment.

## 3. Design

### 3.1 Endpoints

| Method and route | Purpose |
|---|---|
| `GET /` | Service name and version |
| `GET /traffic` | State of all road segments |
| `GET /traffic/<id>` | State of one segment (404 if it does not exist) |
| `POST /traffic/<id>/report` | Update the average speed of a segment, body `{"avg_speed": 20}` (400 if the value is invalid) |
| `GET /health` | **Liveness probe**: 200 `ok`, or 500 `unhealthy` after a crash |
| `GET /ready` | **Readiness probe**: 503 during the first 5 seconds (warm-up, variable `READY_DELAY`), 503 after a crash, 200 otherwise |
| `POST /crash` | Simulates a failure: `/health` and `/ready` now answer errors |

### 3.2 Congestion rule

The congestion level compares the current average speed with the normal speed ("free flow") of the road:

| Speed / normal speed | Level |
|---|---|
| 75 % or more | `fluid` |
| 40 % to 75 % | `moderate` |
| 20 % to 40 % | `heavy` |
| under 20 % | `blocked` |

The data contains 6 segments between Douala, Yaounde, Bafoussam, Bamenda, Bertoua and Limbe (roads N3, N4, N5, N6 and N10). It is kept in memory, so it is reset when the container restarts.

## 4. Implementation

- **Language and framework:** Python 3.12 and Flask 3.0.3.
- **Server:** gunicorn 22 with **one worker and 4 threads**. With one worker, all requests share the same state, so after `POST /crash` every request sees the unhealthy state (with several workers, only one of them would be unhealthy).
- **Files of this part:** `app.py`, `test_app.py`, `requirements.txt`, `requirements-dev.txt`, `Dockerfile`, `.dockerignore`.

`requirements.txt`:

```
Flask==3.0.3
gunicorn==22.0.0
```

## 5. Unit tests

The file `test_app.py` has **19 tests** with pytest:

- 8 tests of the congestion rule at its limits (for example 60 km/h on an 80 km/h road is `fluid`, 59 km/h is `moderate`), and 1 test of the error for a wrong normal speed;
- tests of the routes: list, one segment, segment not found, update of a speed, and 4 cases of wrong input (empty body, text, negative number, boolean);
- tests of the probes: `/health` and `/ready` are 200 at the start, and after `POST /crash` they are 500 and 503.

Command: `pip install -r requirements-dev.txt && python -m pytest`

Result on my computer: **19 passed in 0.56s**.

![pytest: 19 passed](images/01-pytest.png)

## 6. The Dockerfile

```dockerfile
# Small base image (alpine) to save bandwidth
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install the libraries first: Docker keeps this layer in its cache
# as long as requirements.txt does not change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only the application code is copied (tests and dev files are excluded by .dockerignore)
COPY app.py .

# Do not run as root
RUN adduser -D appuser
USER appuser

EXPOSE 5000

# Used by "docker run" / Docker Desktop. Kubernetes uses its own probes (see k8s/deployment.yaml)
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1

# One worker with threads: all requests share the same state (needed by the /crash demo)
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "app:app"]
```

`.dockerignore`:

```
__pycache__
*.pyc
.pytest_cache
.venv
venv
test_app.py
requirements-dev.txt
README.md
k8s
.github
.git
```

| Choice | Reason |
|---|---|
| `python:3.12-alpine` | Alpine images are much smaller than the standard ones, which saves bandwidth |
| `COPY requirements.txt` and `pip install` **before** `COPY app.py` | Docker keeps the layer of the libraries in its cache. When only the code changes, the next builds do not download the libraries again |
| `pip install --no-cache-dir` | The download cache of pip is not kept in the image |
| `COPY app.py` only, with a `.dockerignore` | Tests, development files and the Git folder stay out of the image |
| `adduser` and `USER appuser` | The application does not run as root (security) |
| `HEALTHCHECK` | Docker itself marks the container `healthy` or `unhealthy`. Kubernetes ignores it and uses its own probes |
| `gunicorn`, 1 worker, 4 threads | A real production server, and shared state for the crash demo |
| `EXPOSE 5000` | The application listens on port 5000 inside the container |

## 7. Build and run

```bash
docker build -t traffic-monitor:v1 .
docker run -d --name traffic -p 5001:5000 traffic-monitor:v1
```

The build took **22.1 seconds** the first time. It has 6 steps (base image, `WORKDIR`, `COPY requirements.txt`, `pip install`, `COPY app.py`, `adduser`).

![docker build](images/02-docker-build.png)

The final image is **84.1 MB** on disk (20.2 MB of content, which is what is transferred).

## 8. Verification

### 8.1 The application works in the container

`http://localhost:5001/traffic` returns the 6 road segments with their congestion level (for example Douala to Yaounde `moderate`, Yaounde to Bertoua `heavy`, Douala to Limbe `blocked`).

![/traffic](images/04-traffic-endpoint.png)

### 8.2 The failure simulation

```bash
curl -i localhost:5001/health      # 200 OK        {"status":"ok"}
curl -X POST localhost:5001/crash  #               {"status":"the application is now unhealthy"}
curl -i localhost:5001/health      # 500 INTERNAL SERVER ERROR   {"status":"unhealthy"}
```

![crash test](images/03-crash-test.png)

Docker runs its own health check every 15 seconds. About a minute after the crash, `docker ps` shows the container as **unhealthy**. With plain Docker, nothing restarts it. This is what the Kubernetes liveness probe will fix in the next part of the project, by restarting the container automatically.

![docker ps unhealthy](images/05-docker-ps-unhealthy.png)

## 9. Delivery with Git

I worked on a separate branch, `feature/app-dockerfile`, so that my files do not conflict with the work of the other members. The branch has one commit, "Add traffic API, unit tests and Dockerfile", with 7 files (+246 lines), and I opened **pull request #1** towards `main`. GitHub reports "No conflicts with base branch".

```bash
git checkout -b feature/app-dockerfile
git add .
git commit -m "Add traffic API, unit tests and Dockerfile"
git push -u origin feature/app-dockerfile
```

![pull request #1](images/06-pull-request.png)

## 10. Information for the other parts of the project

| Information | Value |
|---|---|
| Dockerfile | at the root of the repository |
| Port of the application | **5000** |
| Liveness probe | `GET /health` |
| Readiness probe | `GET /ready` (503 during the first 5 seconds, so use `initialDelaySeconds` of about 5) |
| Failure simulation | `POST /crash` |
| Tests (for the `test` job) | `pip install -r requirements-dev.txt && python -m pytest` |
| Build (for the `build` job) | `docker build -t <user>/traffic-monitor:<tag> .` |

## 11. Problems met and solutions

| Problem | Cause | Solution |
|---|---|---|
| `Cannot connect to the Docker daemon` | Docker Desktop was not started | `open -a Docker`, then wait until `docker info` works |
| `403 Forbidden` with `Server: AirTunes` when calling port 5000 | On macOS, port 5000 is used by the AirPlay Receiver, so the request never reached my container | I mapped the container on another port of my computer: `-p 5001:5000`. Nothing changes inside the container, which still uses port 5000 |

## 12. Technical skills used

Python and Flask (REST API), automated testing with pytest, gunicorn, Docker image optimization (alpine, layer caching, `.dockerignore`, non-root user, healthcheck), Docker commands (`build`, `run`, `ps`, `images`), Git (branch, commit, push, pull request) and health checks for Kubernetes.
