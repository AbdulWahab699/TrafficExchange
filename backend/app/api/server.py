"""Run from backend with python -m app.api.server."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import uvicorn
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..inference.matcher import evaluate
from ..knowledge.contracts import Revision
from ..knowledge.errors import KnowledgeError
from ..knowledge.persistence import Store
from ..knowledge.registry import spec_for, validate_value
from ..knowledge.service import KnowledgeService
from .contracts import Command, Delete, Edit, Preview
from .runtime import Runtime
from .views import Data, trace

ORIGINS = [
    f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, 8000)
]


def create_app(store: Store | None = None) -> FastAPI:
    runtime: Runtime
    ticker: asyncio.Task[None]

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal runtime, ticker
        runtime = Runtime(KnowledgeService(store or Store()))
        ticker = asyncio.create_task(runtime.loop())
        try:
            yield
        finally:
            ticker.cancel()
            with suppress(asyncio.CancelledError):
                await ticker

    app = FastAPI(title="TrafficMind", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ORIGINS,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(KnowledgeError)
    async def knowledge_error(_: Request, exc: KnowledgeError) -> JSONResponse:
        status = {
            "REVISION_CONFLICT": 409,
            "TRACE_EXPIRED": 410,
            "RULE_NOT_FOUND": 404,
            "TRACE_NOT_FOUND": 404,
            "PERSISTENCE_FAILED": 503,
            "KNOWLEDGE_CORRUPTED": 503,
        }.get(exc.code, 422)
        return JSONResponse(
            {"detail": {"code": exc.code, "field": exc.field}}, status_code=status
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            {
                "detail": [
                    {"field": ".".join(map(str, e["loc"])), "code": e["type"]}
                    for e in exc.errors()
                ]
            },
            status_code=422,
        )

    @app.get("/api/health")
    async def health() -> Data:
        if ticker.done():
            raise HTTPException(503, "Clock stopped")
        w = runtime.world
        r = w.knowledge
        return dict(
            ready=True,
            run_id=str(w.run),
            revision=r.revision,
            count=len(r.rules),
            enabled_count=r.enabled_count,
            warnings=r.warnings,
        )

    @app.get("/api/rules")
    async def rules(
        search: str = "",
        module: str | None = None,
        priority: int | None = None,
        enabled: bool | None = None,
        page: int = 1,
        page_size: int = 9,
    ) -> Data:
        result = runtime.service.list_rules(
            search=search,
            category=module,
            priority=priority,
            enabled=enabled,
            page=page,
            page_size=page_size,
        )
        return dict(
            revision=result.revision,
            items=result.items,
            filtered=result.filtered,
            total=result.total,
            enabled_count=result.enabled_count,
            counts=dict(result.counts),
            pages=result.pages,
            page=page,
            page_size=page_size,
            warnings=runtime.world.knowledge.warnings,
        )

    @app.post("/api/rules/validate")
    async def preview(body: Preview) -> Data:
        proposal = runtime.service.validate(body.draft, body.expected_revision, rid=body.id)
        rule = proposal.get(body.id) if body.id is not None else proposal.rules[-1]
        for name, value in body.facts.items():
            spec_for(name)
            if value is not None:
                validate_value(name, value)
        decision = evaluate(rule, body.facts)
        return dict(
            revision=body.expected_revision,
            valid=True,
            rule=rule,
            matched=decision.result,
            operands=decision.operands,
            warnings=proposal.warnings,
        )

    def publish(r: Revision, rid: str, deleted: bool = False) -> Data:
        runtime.world.set_revision(r)
        runtime.dirty = True
        return dict(
            id=rid,
            revision=r.revision,
            enabled_count=r.enabled_count,
            rule=None if deleted else r.get(rid),
            warnings=r.warnings,
        )

    @app.post("/api/rules", status_code=201)
    async def create(body: Edit) -> Data:
        r = runtime.service.create(body.draft, body.expected_revision)
        return publish(r, f"R{r.high_water:03d}")

    @app.put("/api/rules/{rid}")
    async def update(rid: str, body: Edit) -> Data:
        return publish(runtime.service.update(rid, body.draft, body.expected_revision), rid)

    @app.delete("/api/rules/{rid}")
    async def delete(rid: str, body: Delete) -> Data:
        return publish(
            runtime.service.delete(rid, body.expected_revision, confirmed=body.confirmed),
            rid,
            True,
        )

    @app.post("/api/commands")
    async def command(body: Command) -> Data:
        return runtime.command(body)

    @app.get("/api/trace/{run}/{cycle}/{junction}")
    async def history(run: str, cycle: int, junction: str) -> Data:
        return trace(runtime.world.engine.history(run, cycle, junction))

    @app.websocket("/ws")
    async def ws(socket: WebSocket) -> None:
        if socket.headers.get("origin") not in (None, *ORIGINS):
            await socket.close(code=1008)
            return
        await socket.accept()
        queue: asyncio.Queue[Data] = asyncio.Queue(maxsize=1)
        initial = runtime.frame()
        runtime.clients.add(queue)

        async def sender() -> None:
            frame = initial
            while True:
                async with asyncio.timeout(5):
                    await socket.send_json(frame)
                # Do not let a reconnect or a delayed socket create a burst.
                await asyncio.sleep(0.1)
                previous = frame["seq"]
                frame = await queue.get()
                if frame["seq"] <= previous:
                    raise RuntimeError("non-monotonic snapshot")

        async def reader() -> None:
            while True:
                if (await socket.receive())["type"] == "websocket.disconnect":
                    return

        tasks = [asyncio.create_task(sender()), asyncio.create_task(reader())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (TimeoutError, WebSocketDisconnect, OSError):
            with suppress(RuntimeError, OSError, WebSocketDisconnect):
                await socket.close()
        finally:
            runtime.clients.discard(queue)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    return app


app = create_app()
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, workers=1, ws="websockets-sansio")
