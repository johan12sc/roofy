// Barres par jour, en SVG (aucune librairie). Survoler une barre affiche le jour et sa valeur.
import { useState } from "react";
import { formatDay } from "../format";

const W = 720;
const PAD = { left: 32, right: 4, top: 10, bottom: 22 };

function niceCeil(n: number): number {
  const pow = 10 ** Math.floor(Math.log10(n));
  const f = n / pow;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * pow;
}

type Props = {
  data: { date: string; value: number }[];
  unit: [string, string]; // singulier, pluriel : ["vue", "vues"]
  tone: "views" | "contacts";
  height?: number;
};

export default function BarChart({ data, unit, tone, height = 190 }: Props) {
  const [hover, setHover] = useState<number | null>(null);
  const H = height;
  const max = Math.max(1, ...data.map((d) => d.value));
  // Trois graduations entières au plus
  const step = Math.max(1, niceCeil(max / 2));
  const top = step * Math.ceil(max / step);
  const ticks = Array.from({ length: top / step + 1 }, (_, k) => k * step);

  const innerW = W - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;
  const slot = innerW / Math.max(1, data.length);
  const barW = Math.max(1.5, slot * 0.72);
  const x = (i: number) => PAD.left + i * slot + (slot - barW) / 2;
  const y = (v: number) => PAD.top + (1 - v / top) * innerH;

  const last = data.length - 1;
  const labels = data.length > 0 ? [...new Set([0, Math.round(last / 3), Math.round((last * 2) / 3), last])] : [];

  const onMove = (e: React.PointerEvent<SVGRectElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const i = Math.floor(((e.clientX - rect.left) / rect.width) * data.length);
    setHover(Math.max(0, Math.min(last, i)));
  };
  const h = hover !== null ? data[hover] : null;

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label={`${unit[1]} par jour`}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} className={t === 0 ? "axis-line" : "grid"} />
            <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end" className="axis">
              {t}
            </text>
          </g>
        ))}
        {data.map((d, i) =>
          d.value > 0 ? (
            <rect
              key={d.date}
              x={x(i)}
              y={y(d.value)}
              width={barW}
              height={y(0) - y(d.value)}
              className={`bar bar-${tone}${hover === i ? " bar-hover" : ""}`}
            />
          ) : null
        )}
        {labels.map((i) => (
          <text
            key={i}
            x={PAD.left + i * slot + slot / 2}
            y={H - 5}
            textAnchor={i === 0 ? "start" : i === last ? "end" : "middle"}
            className="axis"
          >
            {formatDay(data[i].date)}
          </text>
        ))}
        <rect
          x={PAD.left}
          y={PAD.top}
          width={innerW}
          height={innerH}
          fill="transparent"
          onPointerMove={onMove}
          onPointerLeave={() => setHover(null)}
        />
      </svg>
      {h && hover !== null ? (
        <div className="chart-tip" style={{ left: `${((PAD.left + hover * slot + slot / 2) / W) * 100}%` }}>
          {formatDay(h.date)} : <strong>{h.value}</strong> {h.value > 1 ? unit[1] : unit[0]}
        </div>
      ) : null}
    </div>
  );
}
