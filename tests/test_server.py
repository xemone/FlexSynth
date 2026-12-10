"""The WebSocket link between the viewport and the Python engine."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from flexsynth import Project
from flexsynth.server.app import WS_BAD_TOKEN, create_app
from flexsynth.server.session import Session

TOKEN = "test-token"


@pytest.fixture
def session() -> Session:
    return Session(Project.new("server-test"))


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    with TestClient(create_app(session, TOKEN)) as c:
        yield c


def _hello(ws: Any) -> dict[str, Any]:
    ws.send_json({"type": "hello", "req": 1})
    msg: dict[str, Any] = ws.receive_json()
    assert msg["type"] == "welcome" and msg["req"] == 1
    return msg


def test_health(client: TestClient) -> None:
    assert client.get("/healthz").json()["status"] == "ok"


def test_viewport_page_is_served(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200 and "FlexSynth" in r.text


def test_wrong_token_is_refused(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect) as e, client.websocket_connect("/ws?token=wrong") as ws:
        ws.receive_json()
    assert e.value.code == WS_BAD_TOKEN


def test_hello_ping_round_trip(client: TestClient, session: Session) -> None:
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        welcome = _hello(ws)
        assert welcome["project"]["name"] == "server-test"
        assert welcome["native_dialogs"] is False
        assert session.viewport_ready.is_set()
        assert session.viewport_webgl2 is None  # this test client didn't report it
        for i in range(5):
            ws.send_json({"type": "ping", "id": i, "req": 10 + i})
            assert ws.receive_json() == {"type": "pong", "req": 10 + i, "id": i}


def test_bad_messages_get_error_replies(client: TestClient) -> None:
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        ws.send_text("{nope")
        assert ws.receive_json()["type"] == "error"
        ws.send_json({"type": "launch-rockets", "req": 3})
        reply = ws.receive_json()
        assert reply["type"] == "error" and reply["req"] == 3


def test_save_then_open_by_path(client: TestClient, session: Session, tmp_path: Path) -> None:
    session.project.add_frame("ground", role="Ground")
    target = tmp_path / "from_gui.flexsynth"
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        _hello(ws)
        ws.send_json({"type": "project.save", "path": str(target), "req": 2})
        assert ws.receive_json()["type"] == "notice"
        snap = ws.receive_json()
        assert (
            snap["type"] == "project.snapshot" and snap["path"] == str(target) and not snap["dirty"]
        )
        assert Project.load(target).frames[0].name == "ground"

        ws.send_json({"type": "project.new", "name": "blank", "req": 3})
        assert ws.receive_json()["project"]["frames"] == []

        ws.send_json({"type": "project.open", "path": str(target), "req": 4})
        assert ws.receive_json()["type"] == "notice"
        assert ws.receive_json()["project"]["frames"][0]["name"] == "ground"


def test_save_without_path_or_dialog_explains(client: TestClient) -> None:
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        _hello(ws)
        ws.send_json({"type": "project.save", "req": 5})
        reply = ws.receive_json()
        assert reply["type"] == "error" and "path" in reply["message"]


def test_open_bad_file_reports_error(client: TestClient, tmp_path: Path) -> None:
    bad = tmp_path / "bad.flexsynth"
    bad.write_text("garbage", encoding="utf-8")
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        _hello(ws)
        ws.send_json({"type": "project.open", "path": str(bad), "req": 6})
        reply = ws.receive_json()
        assert reply["type"] == "error" and "not a valid FlexSynth file" in reply["message"]


class FakeDialogs:
    def __init__(self, answer: str | None) -> None:
        self.answer = answer

    def ask_open_path(self) -> str | None:
        return self.answer

    def ask_save_path(self, suggested_name: str) -> str | None:
        return self.answer


def test_native_dialog_is_used_when_available(
    client: TestClient, session: Session, tmp_path: Path
) -> None:
    session.dialogs = FakeDialogs(str(tmp_path / "picked"))
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        assert _hello(ws)["native_dialogs"] is True
        ws.send_json({"type": "project.save", "req": 7})
        assert ws.receive_json()["message"] == "Saved picked.flexsynth"
    session.dialogs = FakeDialogs(None)  # the user pressed Cancel
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        _hello(ws)
        ws.send_json({"type": "project.open", "req": 8})
        assert ws.receive_json() == {"type": "notice", "req": 8, "message": "Cancelled"}
