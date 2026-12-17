import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.parser import parse_rules


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return TestClient(app)


SHEET = {
    "title": "Day 1", "date": "2026-12-20", "location": "Kochi", "general_call": "07:00",
    "scenes": [{"number": "2", "description": "late", "time": "15:00"}, {"number": "1", "description": "early", "time": "09:00"}],
    "cast": [{"name": "B", "character": "x", "call_time": "10:00"}, {"name": "A", "character": "y", "call_time": "08:00"}],
}


def test_create_get_sorted(client):
    r = client.post("/api/sheets", json=SHEET)
    assert r.status_code == 201
    got = client.get(f"/api/sheets/{r.json()['id']}").json()
    assert [s["number"] for s in got["scenes"]] == ["1", "2"]
    assert [c["name"] for c in got["cast"]] == ["A", "B"]


def test_update_requires_token(client):
    made = client.post("/api/sheets", json=SHEET).json()
    url = f"/api/sheets/{made['id']}"
    assert client.put(url, json=SHEET).status_code == 403
    ok = client.put(url, json={**SHEET, "title": "Changed"}, headers={"X-Edit-Token": made["edit_token"]})
    assert ok.status_code == 200 and client.get(url).json()["title"] == "Changed"


def test_validation_and_404(client):
    assert client.post("/api/sheets", json={**SHEET, "general_call": "7am"}).status_code == 422
    assert client.get("/api/sheets/nope").status_code == 404


def test_pages_served(client):
    assert client.get("/").status_code == 200
    assert client.get("/s/abc").status_code == 200


def test_parser():
    text = ("SCENES\nSc 12 - INT. KITCHEN - Maya argues with Dev - 09:30\n14A. EXT. ROOFTOP - chase 2pm\n"
            "CAST\nMaya Rao as Priya 07:30\nDev Nair (Arjun) - 8:15 am")
    out = parse_rules(text)
    assert [(s["number"], s["time"]) for s in out["scenes"]] == [("12", "09:30"), ("14A", "14:00")]
    assert out["scenes"][0]["description"] == "INT. KITCHEN - Maya argues with Dev"
    assert [(c["name"], c["character"], c["call_time"]) for c in out["cast"]] == [
        ("Maya Rao", "Priya", "07:30"), ("Dev Nair", "Arjun", "08:15")]


def test_parse_endpoint_falls_back_to_rules(client):
    r = client.post("/api/parse", json={"text": "Sc 3 - Chase 11:00", "default_time": "07:00"}).json()
    assert r["source"] == "rules" and r["scenes"][0]["time"] == "11:00"
