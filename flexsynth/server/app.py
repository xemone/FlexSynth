"""The local web server that connects the Python engine to the 3D viewport.

It listens on 127.0.0.1 only (never on the network) and the WebSocket requires the per-launch
token, so other programs on the machine can't drive the session.
"""

from __future__ import annotations

import json
import secrets
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from flexsynth import __version__
from flexsynth.server import protocol as P
from flexsynth.server.session import Session

DIST_DIR = Path(__file__).resolve().parent.parent / "web" / "dist"

_NOT_BUILT = """<!doctype html><meta charset="utf-8"><title>FlexSynth</title>
<body style="font-family:sans-serif;padding:2em">
<h1>FlexSynth {version}</h1>
<p>The 3D viewport files are missing from <code>{dist}</code>.</p>
<p>If you installed from a source checkout, a developer needs to run <code>make frontend</code>.</p>
</body>"""

WS_BAD_TOKEN = 4401  # WebSocket close code: wrong or missing token


def create_app(session: Session, token: str) -> FastAPI:
    app = FastAPI(title="FlexSynth", version=__version__, docs_url=None, redoc_url=None)
    app.state.session = session

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        if not secrets.compare_digest(ws.query_params.get("token", ""), token):
            await ws.close(code=WS_BAD_TOKEN)
            return
        await ws.accept()

        async def send(msg: BaseModel) -> None:
            await ws.send_text(msg.model_dump_json())

        session.add_client(send)
        try:
            while True:
                text = await ws.receive_text()
                try:
                    raw = json.loads(text)
                except json.JSONDecodeError:
                    await send(P.Error(message="bad message: not JSON"))
                    continue
                await session.handle(raw, send)
        except WebSocketDisconnect:
            pass
        finally:
            session.remove_client(send)

    if (DIST_DIR / "index.html").is_file():
        app.mount("/", StaticFiles(directory=DIST_DIR, html=True), name="viewport")
    else:

        @app.get("/", response_class=HTMLResponse)
        def not_built() -> str:
            return _NOT_BUILT.format(version=__version__, dist=DIST_DIR)

    return app
