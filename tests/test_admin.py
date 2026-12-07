from __future__ import annotations

from fastapi.testclient import TestClient

from api.app import ADMIN_TOKENS, ALERT_HISTORY, ETM_STOP_MODES, STATE, app


def test_admin_auth_position_occupancy_and_reset():
    def _reset():
        ADMIN_TOKENS.clear()
        ALERT_HISTORY.clear()
        ETM_STOP_MODES.clear()
        STATE.latest_etm.clear()
        STATE.trackers.clear()
        STATE.od_ledger.clear()
        STATE.seen_od_ticket_hashes.clear()
        STATE.last_stop_seq.clear()
        STATE.bus_directions.clear()

    _reset()
    try:
        with TestClient(app) as client:
            # Unauthenticated admin routes are blocked
            assert client.get("/v1/admin/overview").status_code == 401
            assert client.post("/v1/admin/reset", json={"reseed_demo": True}).status_code == 401

            # Wrong credentials rejected
            bad = client.post("/v1/admin/login", json={"username": "TransitMindAdmin", "password": "wrong"})
            assert bad.status_code == 401

            # Valid credentials succeed
            ok = client.post("/v1/admin/login", json={"username": "TransitMindAdmin", "password": "Admin"})
            assert ok.status_code == 200
            token = ok.json()["token"]
            headers = {"X-Admin-Token": token}

            # Reset & reseed demo fleet
            rst = client.post("/v1/admin/reset", json={"reseed_demo": True}, headers=headers)
            assert rst.status_code == 200
            assert rst.json()["activeBuses"] == 30

            # Move BUS-01 to S05 in MANUAL mode
            mv = client.post(
                "/v1/admin/buses/BUS-01/position",
                json={"stop_id": "S05", "direction": 1, "stop_mode": "MANUAL", "reset_occupancy": True},
                headers=headers,
            )
            assert mv.status_code == 200
            assert mv.json()["currentStopId"] == "S05"
            assert mv.json()["stopMode"] == "MANUAL"

            # Adjust BUS-01 occupancy to 48 (>90% of 40) -> triggers HIGH alert
            occ = client.post("/v1/admin/buses/BUS-01/occupancy", json={"occupancy": 48}, headers=headers)
            assert occ.status_code == 200
            assert occ.json()["occupancy"] == 48
            assert len(ALERT_HISTORY) >= 1

            # Clear alerts
            clr = client.post("/v1/admin/alerts/clear", headers=headers)
            assert clr.status_code == 200
            assert len(ALERT_HISTORY) == 0

            # Logout invalidates token
            out = client.post("/v1/admin/logout", headers=headers)
            assert out.status_code == 200
            assert client.get("/v1/admin/overview", headers=headers).status_code == 401
    finally:
        _reset()
