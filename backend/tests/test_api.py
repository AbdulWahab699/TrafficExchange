"""One loopback server with a disposable store and two real WebSocket peers."""

import asyncio
import json
import socket
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from websockets.asyncio.client import ClientConnection, connect

from app.api.runtime import Runtime
from app.api.server import create_app
from app.api.views import Data
from app.knowledge.persistence import Store
from app.knowledge.service import KnowledgeService


async def receive(
    peer: ClientConnection, accept: Callable[[Data], bool] = lambda _: True
) -> Data:
    async with asyncio.timeout(12):
        seq = -1
        while True:
            frame = json.loads(await peer.recv())
            assert frame["type"] == "snapshot" and frame["seq"] > seq
            assert frame["metrics"]["active"] == len(frame["vehicles"])
            seq = frame["seq"]
            if accept(frame):
                assert isinstance(frame, dict)
                return frame


async def exercise(client: httpx.AsyncClient, url: str, store: Store) -> None:
    async def call(method: str, path: str, expected: int = 200, **data: Any) -> Data:
        r = await client.request(method, "/api/" + path, json=data or None)
        assert r.status_code == expected, (r.status_code, r.text[:250])
        result = r.json()
        assert isinstance(result, dict)
        return result

    health = await call("GET", "health")
    assert health["ready"] and health["count"] == 410 and health["revision"] == 1
    run = health["run_id"]

    async def cmd(key: str, kind: str, status: int = 200, **payload: Any) -> Data:
        return await call(
            "POST", "commands", status, run_id=run, command_id=key, kind=kind, payload=payload
        )

    async with connect(url, proxy=None) as first, connect(url, proxy=None) as second:
        initial = await receive(first)
        other = await receive(second)
        assert initial["paused"] and initial["time_s"] == 0 and len(initial["junctions"]) == 4
        assert initial["run_id"] == other["run_id"] == run
        await cmd("invalid", "SET_SPEED", 422, speed=3)
        await cmd("invalid", "SET_DENSITY", 422, density=True)
        await cmd("invalid", "SET_AI", 422, ai=1)
        await cmd("invalid", "CREATE_INCIDENT", 422, road="unknown", severity="FULL")
        await cmd("invalid", "SPAWN_AMBULANCE", 422, route="bad")
        await cmd("speed", "SET_SPEED", speed=4)
        await cmd("density", "SET_DENSITY", density=0)
        await cmd("off", "SET_AI", ai=False)
        off = await receive(first, lambda f: not f["ai"])
        assert off["cycle"] is None and off["speed"] == 4 and off["time_s"] == 0
        await cmd("on", "SET_AI", ai=True)
        await cmd("block", "CREATE_INCIDENT", road="I03_I04_EB", severity="PARTIAL")
        blocked = await receive(first, lambda f: bool(f["incidents"]))
        assert blocked["time_s"] == 0 and blocked["incidents"][0]["severity"] == "PARTIAL"
        await cmd("clear", "CLEAR_INCIDENT", road="I03_I04_EB")
        ack = await cmd("a", "SPAWN_AMBULANCE", route="HOSPITAL")
        assert ack == await cmd("a", "SPAWN_AMBULANCE", route="HOSPITAL")
        await cmd("a", "SPAWN_AMBULANCE", 409, route="HOSPITAL_NB")
        await cmd("go", "PLAY")
        active = await receive(first, lambda f: f["time_s"] >= 2.25)
        assert active["vehicles"][0]["id"] == ack["vehicle_id"]
        assert active["metrics"]["demand"] == 1 and not active["incidents"]
        assert (await receive(second, lambda f: f["time_s"] >= 2))["run_id"] == run
        pause = await cmd("pause", "PAUSE")
        frozen = await receive(first, lambda f: f["paused"] and f["time_s"] >= 2)
        assert frozen["time_s"] == pause["time_s"]
        path = f"trace/{run}/{frozen['cycle']}/I-01"
        old = await call("GET", path)
        assert old["revision"] == 1 and old["selected"]["rule_id"] == "R267"
        assert len(old["approaches"]) == 4 and old["feedback"] == "GRANTED"
        print("LIVE two clients, clock, controls, duplicate suppression and R267 trace passed")
    async with connect(url, proxy=None) as peer:
        fresh = await receive(peer)
        assert fresh["seq"] > frozen["seq"] and fresh["time_s"] == frozen["time_s"]
        page = await call("GET", "rules?module=emergency_management&search=R267&enabled=true")
        assert page["filtered"] == 1 and page["total"] == 410
        draft = page["items"][0]
        del draft["id"]
        draft["conditions"][1]["value"] = 7
        before = store.pointer.read_bytes()
        preview = await call(
            "POST",
            "rules/validate",
            expected_revision=1,
            draft=draft,
            facts={"emergency_active": True, "ambulance_eta": 6},
        )
        assert preview["matched"] and store.pointer.read_bytes() == before
        await call("POST", "rules", 422, expected_revision=1, draft={"junk": True})
        new = await call("POST", "rules", 201, expected_revision=1, draft=draft)
        assert new["id"] == "R411" and new["revision"] == 2
        await call("PUT", "rules/R411", 409, expected_revision=1, draft={"enabled": False})
        await call("PUT", "rules/R411", expected_revision=2, draft={"enabled": False})
        await call("DELETE", "rules/R411", 422, expected_revision=3, confirmed=False)
        await call("DELETE", "rules/R411", expected_revision=3, confirmed=True)
        await call("PUT", "rules/R267", expected_revision=4, draft={"enabled": False})
        changed = await receive(peer, lambda f: f["revision"] == 5)
        assert changed["time_s"] == frozen["time_s"] and changed["cycle"] > frozen["cycle"]
        assert (await call("GET", path)) == old
        newtrace = await call("GET", f"trace/{run}/{changed['cycle']}/I-01")
        assert newtrace["revision"] == 5 and all(
            d["rule"]["id"] != "R267"
            for row in newtrace["approaches"]
            for d in row["candidates"]
        )
        reset = await cmd("reset", "RESET")
        assert reset == await cmd("reset", "RESET")
        await cmd("late", "PLAY", 409)
        after = await receive(peer, lambda f: f["run_id"] != run)
        assert after["paused"] and after["time_s"] == 0 and not after["vehicles"]
        assert after["revision"] == 5 and after["run_id"] == reset["run_id"]
        assert not Store(store.path).load().get("R267").enabled
        await call("GET", path, 410)
        print("LIVE reconnect, CRUD, preview, stale revision, history and reset passed")


@pytest.mark.asyncio
async def test_live_integrity(tmp_path: Path) -> None:
    store = Store(tmp_path / "knowledge")
    store.initialize()
    runtime = Runtime(KnowledgeService(store))
    slow: asyncio.Queue[Data] = asyncio.Queue(1)
    runtime.clients.add(slow)
    for _ in range(10):
        runtime.publish()
    assert slow.qsize() == 1 and slow.get_nowait()["seq"] == 10
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host = f"127.0.0.1:{sock.getsockname()[1]}"
        config = uvicorn.Config(
            create_app(store),
            host="127.0.0.1",
            port=0,
            ws="websockets-sansio",
            log_config=None,
            access_log=False,
            timeout_graceful_shutdown=3,
        )
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(15):
                while not server.started:
                    if task.done():
                        await task
                        raise AssertionError("server stopped")
                    await asyncio.sleep(0.02)
            async with httpx.AsyncClient(
                base_url="http://" + host, trust_env=False, timeout=12
            ) as c:
                await exercise(c, "ws://" + host + "/ws", store)
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, 10)
        assert task.done() and not server.server_state.connections
        print("LIVE latest-only queue, isolated storage and server shutdown passed")
