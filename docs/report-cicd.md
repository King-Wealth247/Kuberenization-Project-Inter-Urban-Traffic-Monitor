# Part 3: The CI/CD pipeline (GitHub Actions)

**Project:** Inter-Urban Traffic Monitor (Group 5, CI/CD + Kubernetes)
**Author of this part:** [name, class]
**Branch / pull request:** `feat/GH-Actions` / PR #[n]

## 1. Objective

My part was to automate everything that happens after a developer pushes code, as asked in section 7 of our SRS:

1. **build** the application and the Docker image on every push (FR-10);
2. **test** it with the unit tests and stop the pipeline if one test fails (FR-11);
3. **push** the image to Docker Hub, tagged with the commit SHA, only from `main` (FR-12);
4. **deploy** the application to our Minikube cluster when that is possible (FR-13).

The cluster runs the image built and pushed by the application part: `dsheryl/traffic-monitor:v1` (public on Docker Hub, port 5000, liveness on `/health`, readiness on `/ready`).

## 2. Analysis

| Need | Consequence for the pipeline |
|---|---|
| Every change must be checked, on every branch | The workflow is triggered by `push` without a branch filter |
| Nothing must be published or deployed if the tests failed | The jobs are chained with `needs`: build → test, then push and deploy both wait for test |
| The team already has a tested image on Docker Hub | The Deployment uses `dsheryl/traffic-monitor:v1`; the deploy job applies `k8s/` as it is and does not replace the image |
| We must know which code runs in the cluster | The image tag is the full commit SHA (`github.sha`) |
| Docker Hub credentials must not be in the repository | They are GitHub Actions secrets, read with `secrets.*` |
| GitHub's servers cannot reach a Minikube cluster on our laptop | The deploy job runs on a self-hosted runner installed on the Minikube machine, and it can be switched off with a variable |
| The pipeline must stay green when the runner is off | The deploy job only runs if `DEPLOY_ENABLED` is `true`; otherwise it is skipped, not failed |

## 3. Design

### 3.1 Jobs

| Job | Machine | Runs when | Steps |
|---|---|---|---|
| `1. build` | GitHub, ubuntu-latest | every push | checkout, Python 3.12, `pip install`, syntax check (`compileall`), `docker build`, smoke test of the container |
| `2. test` | GitHub, ubuntu-latest | build succeeded | `pip install -r requirements-dev.txt`, `pytest`, upload of the JUnit report |
| `3. push` | GitHub, ubuntu-latest | test succeeded, branch `main`, `IMAGE_NAME` set | Docker Hub login, build with Buildx, push `:<sha>` and `:latest` |
| `4. deploy` | self-hosted runner (label `minikube`) | test succeeded, branch `main`, `DEPLOY_ENABLED=true` | read the image from `k8s/deployment.yaml`, `kubectl apply -f k8s/`, `kubectl rollout status`, check 2/2 ready and the image, smoke test through the Service, rollback if a step failed |

### 3.2 What happens for each kind of push

| Event | build | test | push | deploy |
|---|---|---|---|---|
| push on a feature branch | runs | runs | skipped | skipped |
| push / merge on `main`, runner off | runs | runs | runs | skipped |
| push / merge on `main`, runner on | runs | runs | runs | runs |
| a test fails | runs | **fails** | not run | not run |

### 3.3 Settings of the repository

| Name | Type | Use |
|---|---|---|
| `REGISTRY_USERNAME` | secret | Docker Hub user for `docker login` |
| `REGISTRY_TOKEN` | secret | Docker Hub access token (Read & Write), not the password |
| `IMAGE_NAME` | variable | `docker.io/<user>/traffic-monitor`; the push job only runs once it is set |
| `DEPLOY_ENABLED` | variable | `true` when the self-hosted runner is online |

## 4. Implementation

The whole pipeline is one file: `.github/workflows/main.yml`.

Some choices I made:

- **`concurrency`**: if I push twice quickly on a feature branch, the old run is cancelled. On `main` a run is never cancelled, so two deployments cannot overlap.
- **`permissions: contents: read`**: the token GitHub gives to the workflow can only read the code.
- **Smoke test in the build job**: the job starts the image and calls `/health` and `/traffic`. This checks the container, not only the Python code. The port is read from the `EXPOSE` line of the Dockerfile, so the test still works if the application port changes.
- **pip cache** (`cache: pip` in `setup-python`): the dependencies are downloaded only once. The build job went from 35 s on the first run to 14 s.
- **Image tags**: `docker/metadata-action` creates the tag with the full SHA (`type=sha,format=long,prefix=`) and `latest`, and adds OCI labels (source repository, commit, date).
- **Buildx cache** (`type=gha`): the Docker layers are kept between runs.
- **Deploy checks**: the job reads the image name from `k8s/deployment.yaml` (`dsheryl/traffic-monitor:v1`). After the rollout, it checks that `readyReplicas` is 2 and that the Deployment really uses that image, then calls `http://traffic-monitor-svc/health` from a temporary curl pod. If one of these steps fails, `kubectl rollout undo` puts the previous version back.
- **Kubernetes manifests** (`k8s/`): Deployment `traffic-monitor` with 2 replicas, container port 5000, readiness probe `GET /ready` (delay 5 s, period 5 s) and liveness probe `GET /health` (delay 15 s, period 10 s), `maxUnavailable: 0` so both pods keep serving during an update; Service `traffic-monitor-svc` of type ClusterIP, port 80 → 5000.

Versions of the actions used: `actions/checkout@v7`, `actions/setup-python@v7`, `actions/upload-artifact@v7`, `docker/setup-buildx-action@v4`, `docker/login-action@v4`, `docker/metadata-action@v6`, `docker/build-push-action@v7`.

I built the pipeline in small steps (first build and test, then push, then deploy), so that each step could be checked alone.

## 5. Results

### 5.1 Runs on the branch `feat/GH-Actions`

| Run | Commit | build | test | push | Result |
|---|---|---|---|---|---|
| #1 | `fae43e9` build and test jobs | ✅ 35 s | ✅ 11 s | (not yet in the file) | success |
| #2 | `e2dcd59` push job | ✅ 22 s | ✅ 10 s | skipped | success |
| #3 | `1706507` push job (new commit message) | ✅ 14 s | ✅ 16 s | skipped | success |

Each run started automatically a few seconds after `git push` (TC-11). The push job is skipped on the branch, as designed.

![Run on push](images/tc11-run-on-push.png)

### 5.2 The test gate

[To do: push a commit with a failing test, add the screenshot of the red run, then revert.]

![Failing test stops the pipeline](images/tc11-test-gate-red.png)

### 5.3 Image on Docker Hub

[To do after the merge into `main`: run number, duration of the push job, and the tag equal to the commit SHA.]

![Docker Hub tags](images/tc12-registry-tags.png)

### 5.4 Deployment

[To do: manual deployment of `dsheryl/traffic-monitor:v1` with `kubectl apply -f k8s/`, and the deploy job run with the runner online.]

![Deploy job](images/tc12-deploy-job.png)

## 6. Problems met and solutions

| Problem | Cause | Solution |
|---|---|---|
| GitHub's servers cannot connect to Minikube | The cluster is only on our local machine | Self-hosted runner on the Minikube PC, and a manual deployment when it is off |
| The runner as a Windows service cannot use `kubectl` | The service account does not have our kubeconfig | Start the runner with `run.cmd` under our own Windows user |
| The push job must not fail before Docker Hub is configured | The secrets did not exist yet | The job only runs when the `IMAGE_NAME` variable is set |
| The deploy job first replaced the image with our own SHA image | The team decided to deploy the image already pushed by the application part | The deploy job now applies `k8s/` as it is (`dsheryl/traffic-monitor:v1`) and only waits for the test job |
| [...] | [...] | [...] |

## 7. Technical skills used

GitHub Actions (workflow syntax, jobs, `needs`, conditions with `if`, outputs, `concurrency`, caches, artifacts, job summaries), secrets and variables, Docker Buildx and Docker Hub, image tagging with the commit SHA, self-hosted runners, `kubectl` rolling updates, health checks and rollback.
