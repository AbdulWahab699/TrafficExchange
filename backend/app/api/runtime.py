"""One asyncio owner. Mutations are synchronous and never yield mid-cycle."""

import asyncio
from collections import deque
from uuid import uuid4

from fastapi import HTTPException

from ..knowledge.service import KnowledgeService
from ..simulation.adaptive import AdaptiveWorld
from ..simulation.network import LANES
from ..simulation.signals import HZ
from .contracts import Ambulance, Command, Density, Incident, Mode, Road, Speed
from .views import Data, snapshot


class Runtime:
    def __init__(self, service: KnowledgeService) -> None:
        self.service = service
        self.world = AdaptiveWorld(service.snapshot())
        self.world.run = uuid4().int
        self.world.paused = True
        self.world.evaluate()
        self.acks: dict[tuple[str, str], tuple[Command, Data]] = {}
        self.clients: set[asyncio.Queue[Data]] = set()
        self.events: deque[Data] = deque(maxlen=32)
        self.seq = 0
        self.last_cycle = 0
        self.dirty = True
        self.next_step = 0.0

    def command(self, cmd: Command) -> Data:
        w = self.world
        key = (cmd.run_id, cmd.command_id)
        payload = cmd.parse()
        if key in self.acks:
            prior, ack = self.acks[key]
            if prior != cmd:
                raise HTTPException(409, {"field": "command_id", "code": "COMMAND_CONFLICT"})
            return ack
        if str(w.run) != cmd.run_id:
            raise HTTPException(409, {"field": "run_id", "code": "STALE_RUN"})
        vid = None
        if cmd.kind == "RESET":
            w.reset()
            w.paused = True
            w.evaluate()
            self.events.clear()
            self.last_cycle = 0
            self.acks.clear()
        elif cmd.kind == "PLAY":
            if w.paused:
                self.next_step = asyncio.get_running_loop().time() + 1 / HZ
            w.paused = False
        elif cmd.kind == "PAUSE":
            w.paused = True
        elif isinstance(payload, Speed):
            if payload.speed not in (0.5, 1, 2, 4):
                raise HTTPException(422, {"field": "payload.speed", "code": "INVALID_SPEED"})
            w.set_speed(payload.speed)
        elif isinstance(payload, Density):
            w.set_density(payload.density)
        elif isinstance(payload, Mode):
            w.set_ai(payload.ai)
        elif isinstance(payload, Ambulance):
            vid = w.request(payload.route)
        elif isinstance(payload, Road):
            k = payload.road
            if k not in LANES or LANES[k].crossing or k.startswith("IN_"):
                raise HTTPException(422, {"field": "payload.road", "code": "INVALID_ROAD"})
            if isinstance(payload, Incident):
                w.incident(k, payload.severity)
            elif k in w.incidents:
                w.incident(k, "NONE")
            else:
                raise HTTPException(404, {"field": "payload.road", "code": "NO_INCIDENT"})
        ack = dict(
            command_id=cmd.command_id,
            run_id=str(w.run),
            kind=cmd.kind,
            accepted=True,
            time_s=w.tick / HZ,
            vehicle_id=vid,
        )
        self.acks[key] = (cmd, ack)
        self.events.append(dict(kind=cmd.kind, cycle=w.sequence, time_s=w.tick / HZ))
        self.dirty = True
        return ack

    def frame(self) -> Data:
        w = self.world
        self.seq += 1
        if w.sequence != self.last_cycle:
            for j, c in w.latest.items():
                if c.selected:
                    self.events.append(
                        dict(
                            junction=j,
                            cycle=c.cycle_id,
                            rule=c.selected.rule_id,
                            state=c.feedback,
                            action=c.selected.kind,
                            time_s=c.traces[0].snapshot.scope.time_s,
                        )
                    )
            self.last_cycle = w.sequence
        return snapshot(w, self.seq, list(self.events))

    def publish(self) -> None:
        if self.clients:
            frame = self.frame()
            for q in self.clients:
                if q.full():
                    q.get_nowait()
                q.put_nowait(frame)
        self.dirty = False

    async def loop(self) -> None:
        clock = asyncio.get_running_loop().time
        next_send = clock()
        while True:
            if not self.world.paused and clock() >= self.next_step:
                self.world.advance()
                self.next_step = max(self.next_step + 1 / HZ, clock() - 0.2)
                self.dirty = True
            if self.dirty and clock() >= next_send:
                self.publish()
                next_send = clock() + 0.1
            await asyncio.sleep(0.005)
