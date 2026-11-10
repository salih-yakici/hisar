import type { CSSProperties, ReactNode } from "react"
import { cn } from "cn"

import { NODES, agents, cores, modelCubes, traces, voiceBars, waves } from "./scene-data"

/** Platform katmanları, alttan üste: silikon (GPU yongası, akan devre izleri), Model Hub (sırayla hizmete giren model
 * kutuları), kurum bilgisi / RAG (akan bilgi, düğümler), agent'lar (robot agent ordusu, ortada ses halkası). Dekoratif;
 * anlamı figure'ün aria-label'ı taşır. Sürekli döngüler CSS (landing.css); azaltılmış harekette durur. */
const TRACES = traces()
const CORES = cores()
const CUBES = modelCubes()
const WAVES = waves()
const BARS = voiceBars()
const AGENTS = agents()

const iris = (alt: boolean) => (alt ? "var(--iris-2)" : "var(--iris-1)")
const vars = (v: Record<string, string>) => v as CSSProperties

/** Levhaların dikey yeri ve salınım evresi; etiket katmanı aynılarını kullanır (birlikte salınırlar). */
export const SLABS = [
  { top: "10%", delay: "-4.5s" },
  { top: "-4%", delay: "-3s" },
  { top: "-18%", delay: "-1.5s" },
  { top: "-32%", delay: "0s" },
] as const

function Slab({ i, face, children }: { i: number; face?: ReactNode; children?: ReactNode }) {
  return (
    <div className="hx-slabw" style={{ top: SLABS[i].top, animationDelay: SLABS[i].delay }}>
      <div className="hx-slab">
        <div className="hx-edge" />
        {face ?? <div className="hx-face" />}
        {children}
      </div>
    </div>
  )
}

function Cube({ className, style, top }: { className: string; style: CSSProperties; top?: ReactNode }) {
  return (
    <div className={cn("hx-cube", className)} style={style}>
      <div className="l" />
      <div className="f" />
      {top}
    </div>
  )
}

export function SlabStack() {
  return (
    <div className="hx-art">
      <Slab
        i={0}
        face={
          <div
            className="hx-face"
            style={{
              background:
                "radial-gradient(circle at 50% 50%, color-mix(in oklab, var(--iris-1) 18%, transparent), transparent 60%), linear-gradient(135deg, color-mix(in oklab, var(--iris-1) 14%, transparent), color-mix(in oklab, var(--iris-2) 30%, transparent))",
            }}
          >
            <svg className="hx-fsvg" viewBox="0 0 200 200">
              {TRACES.map((t) => (
                <g key={t.d}>
                  <path className="hx-trace base" d={t.d} stroke={iris(t.alt)} />
                  <path className="hx-trace pulse" d={t.d} style={{ animationDelay: t.delay }} />
                  <circle cx={t.ex} cy={t.ey} r={2.2} fill={iris(t.alt)} opacity={0.8} />
                </g>
              ))}
            </svg>
          </div>
        }
      >
        <Cube
          className="hx-die"
          style={vars({ left: "35%", top: "35%", width: "30%", height: "30%", "--h": "10px" })}
          top={
            <div className="t">
              {CORES.map((d, n) => (
                <span key={n} className="hx-core" style={{ animationDelay: d }} />
              ))}
            </div>
          }
        />
      </Slab>

      <Slab i={1}>
        {CUBES.map((m) => (
          <Cube
            key={`${m.x}${m.y}`}
            className="hx-model"
            style={vars({ left: m.x, top: m.y, width: "20%", height: "20%", "--h": m.h })}
            top={<div className="t" style={{ animationDelay: m.delay }} />}
          />
        ))}
      </Slab>

      <Slab
        i={2}
        face={
          <div className="hx-face">
            <svg className="hx-fsvg" viewBox="0 0 200 200" preserveAspectRatio="none">
              {WAVES.map((w) => (
                <path
                  key={w.d}
                  className="hx-wave"
                  d={w.d}
                  stroke={iris(w.alt)}
                  style={{ animationDelay: w.delay, opacity: w.opacity }}
                />
              ))}
              {NODES.map((n) => (
                <g key={`${n.x}-${n.y}`}>
                  <circle
                    className="hx-twinkle"
                    cx={n.x}
                    cy={n.y}
                    r={3}
                    fill="#fff"
                    style={{ animationDelay: n.delay }}
                  />
                  <circle cx={n.x} cy={n.y} r={7} fill="none" stroke={iris(n.alt)} strokeWidth={0.8} opacity={0.6} />
                </g>
              ))}
            </svg>
          </div>
        }
      />

      <Slab
        i={3}
        face={
          <div
            className="hx-face"
            style={{
              background:
                "radial-gradient(circle at 1px 1px, rgb(255 255 255 / .22) 1px, transparent 1.6px) 0 0 / 12px 12px, linear-gradient(135deg, color-mix(in oklab, var(--iris-1) 28%, transparent), color-mix(in oklab, var(--iris-2) 26%, transparent))",
            }}
          >
            <svg className="hx-fsvg" viewBox="0 0 200 200">
              {["#fff", "var(--iris-1)", "var(--iris-2)"].map((c, n) => (
                <circle
                  key={c}
                  className="hx-ring"
                  cx={100}
                  cy={100}
                  r={12}
                  fill="none"
                  stroke={c}
                  strokeWidth={1}
                  style={{ animationDelay: `${-n * 0.9}s` }}
                />
              ))}
            </svg>
          </div>
        }
      >
        {BARS.map((b) => (
          <span key={b.x + b.y} className="hx-vbar" style={{ left: b.x, top: b.y, height: b.h, marginTop: `-${b.h}` }}>
            <i style={{ animationDelay: b.delay }} />
          </span>
        ))}
        {AGENTS.map((a) => (
          <span key={a.x + a.y} className={cn("hx-bot", a.on && "on")} style={{ left: a.x, top: a.y }}>
            <span className="hd" style={{ animationDelay: a.delay }} />
            <span className="bd" />
          </span>
        ))}
      </Slab>
    </div>
  )
}

/** Levha etiketleri: maskesiz katmanda, her biri kendi levhasıyla aynı yerde ve evrede salınır. */
export function SlabTags({ labels }: { labels: readonly string[] }) {
  return (
    <div className="hx-layer">
      {SLABS.map((s, i) => (
        <div key={s.top} className="hx-slabw" style={{ top: s.top, animationDelay: s.delay }}>
          <span className="hx-tag">
            <b />
            {labels[i]}
          </span>
        </div>
      ))}
    </div>
  )
}
