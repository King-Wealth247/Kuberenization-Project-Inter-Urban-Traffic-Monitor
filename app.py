"""Inter-Urban Traffic Monitor - small REST API (Flask).

Endpoints
  GET  /                       service information
  GET  /traffic                state of every road segment
  GET  /traffic/<id>           one road segment
  POST /traffic/<id>/report    update the average speed of a segment
  GET  /health                 LIVENESS probe  (200 = process is alive)
  GET  /ready                  READINESS probe (200 = ready to receive traffic)
  POST /crash                  makes the app unhealthy, to demo Kubernetes self-healing
"""
import os
import time

from flask import Flask, jsonify, request

app = Flask(__name__)

START_TIME = time.time()
# The app needs a few seconds to "warm up". Until then /ready answers 503,
# so Kubernetes does not send traffic to a pod that is not ready.
READY_DELAY = float(os.environ.get("READY_DELAY", "5"))
VERSION = os.environ.get("APP_VERSION", "1.0.0")

# Simulated state of the application: set to False by /crash
state = {"healthy": True}

# Road segments between Cameroonian cities (free_flow = normal speed in km/h)
SEGMENTS = {
    1: {"id": 1, "from": "Douala", "to": "Yaounde", "road": "N3", "distance_km": 240, "free_flow": 80, "avg_speed": 35},
    2: {"id": 2, "from": "Yaounde", "to": "Bafoussam", "road": "N4", "distance_km": 290, "free_flow": 80, "avg_speed": 62},
    3: {"id": 3, "from": "Douala", "to": "Bafoussam", "road": "N5", "distance_km": 270, "free_flow": 80, "avg_speed": 70},
    4: {"id": 4, "from": "Yaounde", "to": "Bertoua", "road": "N10", "distance_km": 345, "free_flow": 80, "avg_speed": 18},
    5: {"id": 5, "from": "Bafoussam", "to": "Bamenda", "road": "N6", "distance_km": 70, "free_flow": 60, "avg_speed": 48},
    6: {"id": 6, "from": "Douala", "to": "Limbe", "road": "N3", "distance_km": 70, "free_flow": 70, "avg_speed": 12},
}


def congestion_level(avg_speed, free_flow):
    """Compare the current average speed with the normal speed of the road."""
    if free_flow <= 0:
        raise ValueError("free_flow must be positive")
    ratio = avg_speed / free_flow
    if ratio >= 0.75:
        return "fluid"
    if ratio >= 0.4:
        return "moderate"
    if ratio >= 0.2:
        return "heavy"
    return "blocked"


def describe(segment):
    data = dict(segment)
    data["congestion"] = congestion_level(segment["avg_speed"], segment["free_flow"])
    return data


@app.get("/")
def index():
    return jsonify(service="inter-urban-traffic-monitor", version=VERSION)


@app.get("/traffic")
def traffic():
    return jsonify([describe(s) for s in SEGMENTS.values()])


@app.get("/traffic/<int:segment_id>")
def traffic_one(segment_id):
    segment = SEGMENTS.get(segment_id)
    if segment is None:
        return jsonify(error="Segment not found"), 404
    return jsonify(describe(segment))


@app.post("/traffic/<int:segment_id>/report")
def report(segment_id):
    segment = SEGMENTS.get(segment_id)
    if segment is None:
        return jsonify(error="Segment not found"), 404
    body = request.get_json(silent=True) or {}
    speed = body.get("avg_speed")
    if isinstance(speed, bool) or not isinstance(speed, (int, float)) or speed < 0:
        return jsonify(error="avg_speed must be a positive number"), 400
    segment["avg_speed"] = speed
    return jsonify(describe(segment))


@app.get("/health")
def health():
    """Liveness probe: if this fails, Kubernetes restarts the container."""
    if not state["healthy"]:
        return jsonify(status="unhealthy"), 500
    return jsonify(status="ok")


@app.get("/ready")
def ready():
    """Readiness probe: if this fails, Kubernetes stops sending traffic to the pod."""
    if time.time() - START_TIME < READY_DELAY:
        return jsonify(status="starting"), 503
    if not state["healthy"]:
        return jsonify(status="unhealthy"), 503
    return jsonify(status="ready")


@app.post("/crash")
def crash():
    """Simulates a failure: /health and /ready now answer errors."""
    state["healthy"] = False
    return jsonify(status="the application is now unhealthy"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
