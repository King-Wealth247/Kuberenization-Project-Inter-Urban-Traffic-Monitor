import os

os.environ["READY_DELAY"] = "0"   # no warm-up delay in the tests

import pytest

import app as traffic_app
from app import app, congestion_level, state


@pytest.fixture(autouse=True)
def reset_state():
    state["healthy"] = True
    yield
    state["healthy"] = True


@pytest.fixture
def client():
    return app.test_client()


# ---------- unit tests of the congestion logic ----------
@pytest.mark.parametrize("speed, free_flow, expected", [
    (80, 80, "fluid"),
    (60, 80, "fluid"),
    (59, 80, "moderate"),
    (32, 80, "moderate"),
    (31, 80, "heavy"),
    (16, 80, "heavy"),
    (15, 80, "blocked"),
    (0, 80, "blocked"),
])
def test_congestion_level(speed, free_flow, expected):
    assert congestion_level(speed, free_flow) == expected


def test_congestion_level_rejects_bad_free_flow():
    with pytest.raises(ValueError):
        congestion_level(50, 0)


# ---------- API tests ----------
def test_index(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.get_json()["service"] == "inter-urban-traffic-monitor"


def test_traffic_list(client):
    res = client.get("/traffic")
    assert res.status_code == 200
    data = res.get_json()
    assert len(data) == 6
    assert all("congestion" in s for s in data)


def test_traffic_one_and_404(client):
    assert client.get("/traffic/1").get_json()["from"] == "Douala"
    assert client.get("/traffic/999").status_code == 404


def test_report_updates_congestion(client):
    res = client.post("/traffic/3/report", json={"avg_speed": 5})
    assert res.status_code == 200
    assert res.get_json()["congestion"] == "blocked"
    traffic_app.SEGMENTS[3]["avg_speed"] = 70   # put the data back


@pytest.mark.parametrize("body", [{}, {"avg_speed": "fast"}, {"avg_speed": -3}, {"avg_speed": True}])
def test_report_rejects_bad_input(client, body):
    assert client.post("/traffic/1/report", json=body).status_code == 400


# ---------- probes (the focus of the project) ----------
def test_health_and_ready_ok(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200


def test_crash_makes_probes_fail(client):
    assert client.post("/crash").status_code == 200
    assert client.get("/health").status_code == 500
    assert client.get("/ready").status_code == 503
