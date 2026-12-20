import { memo, useEffect, useRef } from "react";
import { centers, roads, project, type Point } from "./roads";
import { phase, traffic, type Frame, type Junction } from "./live";

const blocks: [number, number, number, number, string, number[], number[]][] = [
  [18, 18, 57, 176, "#d6d0c2", [68], [113, 155]],
  [81, 18, 236, 176, "#d6d0c2", [131, 183, 236, 288], [113, 155]],
  [396.5, 18, 243.5, 176, "#c9c3b4", [525, 592], [53, 101, 149]],
  [719, 18, 197, 176, "#ded8ca", [775, 833, 892], []],
  [18, 273.5, 57, 183, "#cec8b9", [], [306.5, 358, 409]],
  [81, 273.5, 236, 183.5, "#cfc9ba", [159, 240], [306.5, 358, 409]],
  [396.5, 536.5, 243.5, 155, "#d6d0c2", [447, 501, 557, 611], []],
  [719, 536.5, 195, 155, "#b1ae9f", [820, 863], [596]],
];
const City = memo(function City() {
  return (
    <svg
      aria-hidden="true"
      className="scene"
      viewBox="0 0 1200 675"
      preserveAspectRatio="none"
    >
      <defs>
        <clipPath id="cut" clipPathUnits="objectBoundingBox">
          <path
            transform="scale(.0008333333333 .00148148148148)"
            d="M12 101 Q12 75 38 75 H444 A21.5 21.5 0 0 0 465.5 53.5 V34 Q465.5 12 488 12 H850 A36 36 0 1 0 901 62 V637 Q901 664 874 664 H102 Q75 664 75 637 V451 Q75 434 58 434 H38 Q12 434 12 408Z"
          />
        </clipPath>
      </defs>
      <rect width="901" height="675" fill="#7da565" />
      {blocks.map(([x, y, w, h, color, cols, rows], i) => (
        <g key={i}>
          <rect x={x} y={y} width={w} height={h} rx={7} fill={color} />
          <path
            stroke="#b9b4a8"
            strokeWidth={6}
            d={cols
              .map((c) => "M" + c + " " + y + "v" + h)
              .concat(rows.map((r) => "M" + x + " " + r + "h" + w))
              .join(" ")}
          />
        </g>
      ))}
      <rect x="81" y="536.5" width="236" height="127.5" rx="8" fill="#6d9bb3" />
      {Array.from({ length: 48 }, (_, i) => (
        <circle
          key={i}
          cx={412.2 + (i % 8) * 31.48}
          cy={289.4 + Math.floor(i / 8) * 31.5}
          r="7.8"
          fill="#4e7d42"
        />
      ))}
      <rect
        x="741.7"
        y="311"
        width="127.6"
        height="90.4"
        rx="7.5"
        fill="white"
      />
      <text
        x="805.5"
        y="369"
        textAnchor="middle"
        fill="#e7382b"
        fontFamily="Space"
        fontWeight="700"
        fontSize="32"
      >
        H
      </text>
      <path
        stroke="#3b3c3d"
        strokeWidth="67.5"
        d="M0 233.7H910 M0 496.5H910 M356.7 0V675 M679.3 0V675"
      />
      <path
        stroke="#d9d9d4"
        strokeWidth="2.25"
        strokeDasharray="16.5 16.5"
        d="M12 233.7H323 M405.5 233.7H646 M713 233.7H901 M75 496.5H323 M405.5 496.5H646 M713 496.5H901 M356.7 85.7V200 M356.7 284V463 M356.7 531v1 M356.7 548V675 M679.3 19.8V200 M679.3 284V463 M679.3 531V675"
      />
    </svg>
  );
});
const colors = [
  0x405e82, 0xb13838, 0xe3b145, 0x2c6755, 0xdbdbd6, 0x454545, 0x99a8b1,
  0x813636,
];
function Cars({ frame }: { frame: Frame | null }) {
  const ref = useRef<HTMLDivElement>(null);
  const latest = useRef(frame);
  useEffect(() => {
    latest.current = frame;
  }, [frame]);
  useEffect(() => {
    let disposed = false,
      dispose = () => {};
    const host = ref.current!;
    async function start() {
      const { Application, Graphics } = await import("pixi.js");
      if (disposed) return;
      const app = new Application();
      await app.init({
        width: 1200,
        height: 675,
        backgroundAlpha: 0,
        resolution: Math.min(2, Math.max(1.5, window.devicePixelRatio)),
        antialias: true,
        preference: "canvas",
        autoStart: false,
      });
      dispose = () => app.destroy(true, { children: true });
      if (disposed) {
        dispose();
        return;
      }
      host.appendChild(app.canvas);
      const shapes = new Map<string, InstanceType<typeof Graphics>>();
      const motion = new Map<
        string,
        {
          x: number;
          y: number;
          u: number;
          v: number;
          start: number;
          duration: number;
        }
      >();
      let old: Frame | null = null,
        lastTime = 0;
      app.ticker.add(() => {
        const now = performance.now(),
          f = latest.current;
        if (!f) return;
        if (old !== f) {
          const reset = old?.run_id !== f.run_id;
          const ids = new Set(f.vehicles.map((v) => v.id));
          for (const [id, g] of shapes)
            if (reset || !ids.has(id)) {
              g.destroy();
              shapes.delete(id);
              motion.delete(id);
            }
          for (const v of f.vehicles) {
            const seg = roads[v.lane];
            if (!seg) continue;
            const [u, w] = project(v.lane, v.progress, v.route);
            let g = shapes.get(v.id);
            if (!g) {
              g = new Graphics();
              if (v.kind === "AMBULANCE") {
                g.roundRect(-12, -6, 24, 12, 3.5)
                  .fill(0xe83d31)
                  .roundRect(-10, -4.4, 20, 8.8, 2)
                  .fill(0xffffff);
                g.circle(17, -5, 2.2).fill(0xff4032);
              } else {
                const color =
                  colors[(Number(v.id.slice(1)) * 5 + 2) % colors.length]!;
                g.roundRect(-12, -6, 24, 12, 4)
                  .fill(color)
                  .roundRect(-12, -6, 24, 12, 4)
                  .fill({ color: 0, alpha: 0.25 })
                  .roundRect(-6, -6, 18, 12, 4)
                  .fill(color);
              }
              app.stage.addChild(g);
              shapes.set(v.id, g);
              g.position.set(u, w);
            }
            const angle = Math.atan2(
              seg.to[1] - seg.from[1],
              seg.to[0] - seg.from[0],
            );
            g.rotation = angle;
            motion.set(v.id, {
              x: g.x,
              y: g.y,
              u,
              v: w,
              start: now,
              duration:
                reset || f.paused || !old || f.time_s === old.time_s
                  ? 0
                  : Math.min(180, Math.max(65, now - lastTime)),
            });
          }
          // Keep tightly queued vehicle icons distinct in the reference's compressed lanes.
          for (const [id, pos] of motion) {
            const g = shapes.get(id)!;
            let gap = 26;
            for (const [other, point] of motion) {
              if (other === id) continue;
              const dx = pos.u - point.u,
                dy = pos.v - point.v;
              if (Math.abs(dx) < 26 && Math.abs(dy) < 26)
                gap = Math.min(gap, Math.hypot(dx, dy));
            }
            const width = Math.max(0.32, Math.min(1, (gap - 1.5) / 24));
            g.scale.set(width, Math.max(0.62, Math.sqrt(width)));
          }
          lastTime = now;
          old = f;
        }
        for (const [id, m] of motion) {
          const t = m.duration ? Math.min(1, (now - m.start) / m.duration) : 1;
          shapes
            .get(id)!
            .position.set(m.x + (m.u - m.x) * t, m.y + (m.v - m.y) * t);
        }
        host.dataset.cars = String(shapes.size);
      });
      app.start();
    }
    void start().catch(() => {
      if (!disposed) host.textContent = "Map renderer unavailable";
    });
    return () => {
      disposed = true;
      dispose();
    };
  }, []);
  return <div ref={ref} className="cars" aria-hidden="true" />;
}
function label(j: Junction | undefined) {
  return j ? phase(j) + " " + Math.ceil(j.remaining_s) + "s" : "—";
}
export function MapView({
  frame,
  selected,
  pick,
}: {
  frame: Frame | null;
  selected: string;
  pick: (id: string) => void;
}) {
  return (
    <>
      <div className="map">
        <City />
        <svg
          className="scene"
          viewBox="0 0 1200 675"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {frame?.incidents.map((i) => {
            const r = roads[i.road];
            if (!r) return null;
            return (
              <g key={i.road}>
                <title>
                  {i.severity} · {r.label}
                </title>
                <path
                  d={"M" + r.from + "L" + r.to}
                  stroke={i.severity === "FULL" ? "#ed4334" : "#ffaf28"}
                  strokeDasharray="4 6"
                  strokeWidth={12}
                  opacity={0.85}
                />
              </g>
            );
          })}
          {frame?.vehicles
            .filter((v) => v.kind === "AMBULANCE" && roads[v.lane])
            .map((v) => {
              const [x, y] = project(v.lane, v.progress, v.route);
              const north = v.route === "HOSPITAL_NB";
              const turn: Point = north ? [695.3, 210] : [699, 248.7];
              const dest = north ? [810, 210] : [699, 356];
              return (
                <polyline
                  key={v.id}
                  points={[
                    [x, y],
                    ...(v.lane.startsWith("HOSPITAL") ? [] : [turn]),
                    dest,
                  ].join(" ")}
                  fill="none"
                  stroke={v.blocked ? "#ff4032" : "#ff6500"}
                  strokeWidth={3}
                  strokeDasharray="9 6"
                />
              );
            })}
        </svg>
        <Cars frame={frame} />
      </div>
      {Object.entries(centers).map(([id, [x, y]]) => {
        const j = frame?.junctions.find((a) => a.id === id),
          hot = id === selected;
        const level = j ? traffic(j) : "—";
        return (
          <div
            className={"pin " + (hot ? "chosen" : "")}
            key={id}
            style={{ left: x / 12 + "%", top: y / 6.75 + "%" }}
          >
            <button
              className="target"
              aria-label={"Select " + id}
              onClick={() => pick(id)}
              aria-pressed={hot}
            />
            <button className="map-label" onClick={() => pick(id)}>
              <b>{id}</b> · {label(j)}
              <br />
              <i className={level} /> {level} · {j?.waiting ?? "—"} veh
            </button>
          </div>
        );
      })}
    </>
  );
}
