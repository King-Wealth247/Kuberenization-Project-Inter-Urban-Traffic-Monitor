# Traffic Monitor: Kubernetes Deployment

This folder contains the Kubernetes manifests used to deploy the Traffic Monitor app on a local Minikube cluster, plus the steps to deploy, validate and test self-healing.

## Contents

| File | Purpose |
|------|---------|
| `deployment.yaml` | Deployment running the app (2 replicas, port 5000) |
| `service.yaml` | Service `traffic-monitor-svc` exposing the app on port 80 |
| `ingress.yaml` | Ingress routing external traffic to the service |

**Image:** `dsheryl/traffic-monitor:v1`

## Prerequisites

- Docker
- Minikube
- kubectl

## Deploy

```bash
# Start the cluster
minikube start

# Apply the manifests
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml   # requires the ingress addon: minikube addons enable ingress
```

## Validate

```bash
# Pods, deployment, replica set and service should be healthy
kubectl get pods
kubectl get deployment,rs,svc

# Expect 2/2 replicas Ready and pods in Running state
kubectl describe deployment traffic-monitor
```

Access the app:

```bash
minikube service traffic-monitor-svc --url
curl $(minikube service traffic-monitor-svc --url)
```

Check that probes pass (no probe failures in the events):

```bash
kubectl describe pod <pod-name>
```

## Self-Healing Test: Pod Deletion

This test shows that the ReplicaSet recreates a pod that is deleted.

1. Watch the pods in one terminal:
   ```bash
   kubectl get pods -w
   ```
2. Delete one pod in a second terminal:
   ```bash
   kubectl delete pod <pod-name>
   ```
3. Observe the old pod terminating and a new pod being created until the count returns to 2/2.
4. Capture the event trail:
   ```bash
   kubectl get events --sort-by=.metadata.creationTimestamp > events.txt
   ```

### Result observed

| Stage | State |
|-------|-------|
| Before | 2 replicas running, including `traffic-monitor-56db559f87-5qlmk` |
| Action | `kubectl delete pod traffic-monitor-56db559f87-5qlmk` |
| After | 2 pods `1/1 Running`: `traffic-monitor-56db559f87-78gpx` (existing) and `traffic-monitor-56db559f87-gc6sn` (new replacement) |

Both pods share the same ReplicaSet hash (`56db559f87`), so no rollout took place. The ReplicaSet restored the desired replica count automatically.

Recovery time: _[add measured time, if recorded]_

## Useful Commands

```bash
kubectl get events --sort-by=.metadata.creationTimestamp   # event history (kept ~1 hour)
kubectl logs <pod-name>                                    # application logs
kubectl rollout history deployment traffic-monitor         # deployment revisions
kubectl scale deployment traffic-monitor --replicas=3      # scale up (set back to 2 afterwards)
minikube logs                                              # cluster logs
```

## Known Issues and Notes

- The ingress backend port should be `80` (the service port), not `5000` (the container port). _[Update this note to say whether it was fixed and whether the ingress was tested.]_
- Events expire after about an hour, so save them promptly as evidence.
- Minikube runs a single node, so self-healing covers pod and container failures but not loss of the node itself.

## Evidence

Test evidence (event logs, command outputs, screenshots) is stored in `evidence/`. _[Adjust the folder name to match what you commit.]_
