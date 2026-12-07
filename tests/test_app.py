from __future__ import annotations

from pathlib import Path

from flask.testing import FlaskClient

from app import SECURITY_HEADERS, create_app

INJECTION = "x' OR '1'='1"


def test_health(client: FlaskClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_create_and_read_note(client: FlaskClient, auth: dict[str, str]) -> None:
    created = client.post("/api/notes", json={"title": " First ", "body": "hello"}, headers=auth)
    assert created.status_code == 201
    note_id = created.get_json()["id"]

    fetched = client.get(f"/api/notes/{note_id}")
    assert fetched.status_code == 200
    assert fetched.get_json()["title"] == "First"
    assert len(client.get("/api/notes").get_json()) == 1


def test_delete_note(client: FlaskClient, auth: dict[str, str]) -> None:
    note_id = client.post("/api/notes", json={"title": "t", "body": "b"}, headers=auth).get_json()["id"]
    assert client.delete(f"/api/notes/{note_id}", headers=auth).status_code == 204
    assert client.get(f"/api/notes/{note_id}").status_code == 404
    assert client.delete(f"/api/notes/{note_id}", headers=auth).status_code == 404


def test_writes_need_the_api_key(client: FlaskClient) -> None:
    note = {"title": "t", "body": "b"}
    assert client.post("/api/notes", json=note).status_code == 401
    assert client.post("/api/notes", json=note, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.delete("/api/notes/1").status_code == 401


def test_unset_api_key_refuses_writes(tmp_path: Path) -> None:
    app = create_app({"DATABASE": str(tmp_path / "t.db"), "API_KEY": ""})
    response = app.test_client().post(
        "/api/notes", json={"title": "t", "body": "b"}, headers={"X-API-Key": ""}
    )
    assert response.status_code == 401


def test_invalid_input_is_rejected(client: FlaskClient, auth: dict[str, str]) -> None:
    bad_payloads = [
        None,
        ["not", "an", "object"],
        {"title": "", "body": "b"},
        {"title": "t"},
        {"title": 5, "body": "b"},
        {"title": "x" * 121, "body": "b"},
        {"title": "t", "body": "x" * 4001},
    ]
    for payload in bad_payloads:
        response = client.post("/api/notes", json=payload, headers=auth)
        assert response.status_code == 400, payload


def test_oversized_request_is_rejected(client: FlaskClient, auth: dict[str, str]) -> None:
    response = client.post(
        "/api/notes", data="x" * (17 * 1024), headers={**auth, "Content-Type": "application/json"}
    )
    assert response.status_code == 413


def test_sql_injection_is_stored_as_text(client: FlaskClient, auth: dict[str, str]) -> None:
    client.post("/api/notes", json={"title": "secret", "body": "b"}, headers=auth)
    created = client.post("/api/notes", json={"title": INJECTION, "body": "b"}, headers=auth)
    assert created.status_code == 201
    notes = client.get("/api/notes").get_json()
    assert [note["title"] for note in notes] == ["secret", INJECTION]


def test_non_integer_id_is_not_routed(client: FlaskClient) -> None:
    assert client.get("/api/notes/1%20OR%201=1").status_code == 404


def test_security_headers_on_every_response(client: FlaskClient) -> None:
    for path in ("/health", "/api/notes", "/does-not-exist"):
        response = client.get(path)
        for name, value in SECURITY_HEADERS.items():
            assert response.headers.get(name) == value, (path, name)


def test_errors_are_json_without_details(client: FlaskClient) -> None:
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Not Found"}
