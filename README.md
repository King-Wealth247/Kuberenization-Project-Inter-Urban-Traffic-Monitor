# High-Availability Kubernetes Deployment & Self-Healing Demo

A cloud-native DevOps project demonstrating **High Availability (HA)** and **automated pod self-healing** in Kubernetes using **Liveness and Readiness probes**, backed by an optimized Alpine container and a complete GitHub Actions CI/CD pipeline.

---

## 🎯 Project Focus

* **High Availability & Self-Healing:** Simulating application crashes and verifying Kubernetes' ability to automatically detect failures and restart unhealthy pods without downtime.
* **Kubernetes Health Checks:** Configuring and demonstrating **Liveness Probes** (to restart deadlocked/crashed containers) and **Readiness Probes** (to control traffic routing until a pod is ready).

---

## 📦 Key Deliverables

- [x] **Optimized `Dockerfile`:** Lightweight multi-stage or Alpine-based image for fast builds and minimal attack surface.
- [x] **CI/CD Pipeline (`.github/workflows/main.yml`):** Automated workflow triggered on every `push` with `build`, `test`, `push`, and `deploy` jobs.
- [x] **Kubernetes Manifests (`k8s/`):** Production-style declarative configurations (`deployment.yaml`, `service.yaml`, and `ingress.yaml`).
- [x] **Proof of Deployment:** Screenshots demonstrating the running application and pod self-healing behavior on a local cluster (`Minikube` / `K3s`).
- [x] **Project Report:** Comprehensive documentation covering system analysis, architecture design, implementation steps, and technical skills applied.

---

## 🗂️ Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── main.yml          # CI/CD pipeline (build, test, push, deploy)
├── k8s/
│   ├── deployment.yaml       # Deployment with Liveness & Readiness probes
│   ├── service.yaml          # ClusterIP / NodePort service definition
│   └── ingress.yaml          # Ingress routing rules (if applicable)
├── docs/
│   ├── screenshots/          # Proof of deployment & self-healing demos
│   └── report.md             # Project analysis, design, and implementation report
├── Dockerfile                # Optimized Alpine-based container image
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites
* [Docker](https://docker.com)
* [kubectl](https://kubernetes.io)
* Local Kubernetes cluster: [Minikube](https://k8s.io) or [K3s](https://k3s.io)

### 1. Build & Run Locally with Docker
```bash
docker build -t <your-dockerhub-username>/<app-name>:latest .
docker run -p 8080:8080 <your-dockerhub-username>/<app-name>:latest
```

### 2. Deploy to Local Kubernetes Cluster
```bash
# Start Minikube (if using Minikube)
minikube start

# Apply Kubernetes manifests
kubectl apply -f k8s/

# Verify pods and services
kubectl get pods -w
kubectl get svc
```

---

## 🩺 Testing High Availability & Self-Healing

To demonstrate Kubernetes self-healing via **Liveness and Readiness probes**:

1. **Monitor pods in real time:**
   ```bash
   kubectl get pods -w
   ```
2. **Simulate a crash** (e.g., hitting a `/crash` endpoint or killing the main process inside a pod):
   ```bash
   kubectl exec -it <pod-name> -- kill 1
   ```
3. **Observe recovery:**
   * The **Readiness probe** immediately removes the failing pod from Service load-balancing endpoints.
   * The **Liveness probe** detects the failure and triggers kubelet to restart the container automatically (`RESTARTS` count increments while service availability is maintained via replica pods).

---

## 🔄 CI/CD Workflow

Every `git push` triggers `.github/workflows/main.yml`, executing four stages:
1. **Build:** Builds the Alpine Docker image.
2. **Test:** Runs automated unit/integration and container health checks.
3. **Push:** Tags and pushes the verified image to the container registry.
4. **Deploy:** Applies updated manifests to the target Kubernetes cluster.

---

## 📸 Proof of Deployment

> *Add screenshots of `kubectl get pods`, active probes (`kubectl describe pod`), and the live application running on Minikube/K3s inside `docs/screenshots/` and link them here.*

---

## 📄 Project Report

See the full technical write-up—including **Analysis, Design, Implementation, and Technical Skills**—in [`docs/report.md`](docs/report.md).
