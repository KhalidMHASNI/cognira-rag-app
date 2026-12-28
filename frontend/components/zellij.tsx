import type { DocumentItem } from "@/lib/utils";

/** Glazes used by Fes tile makers: [tile, text on the tile]. */
const GLAZES = [
  ["#2455c3", "#ffffff"],
  ["#e3a008", "#10231f"],
  ["#a63a2b", "#ffffff"],
  ["#17818a", "#ffffff"],
  ["#4fb58d", "#10231f"],
  ["#7db4e6", "#10231f"],
] as const;

/** A document keeps the same glaze everywhere: library, mosaic, citations, evidence. */
export function glazeFor(documentId: string) {
  let h = 0;
  for (const ch of documentId) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  const [tile, ink] = GLAZES[h % GLAZES.length];
  return { tile, ink };
}

const round = (n: number) => Math.round(n * 100) / 100;

/** Khatam: the eight-pointed star made by two overlapping squares. */
function starPoints(cx: number, cy: number, r: number) {
  return Array.from({ length: 16 }, (_, k) => {
    const radius = k % 2 ? r * 0.7654 : r;
    const angle = (k * Math.PI) / 8;
    return `${round(cx + radius * Math.cos(angle))},${round(cy + radius * Math.sin(angle))}`;
  }).join(" ");
}

/** The cross left between four neighbouring stars. */
function crossPoints(x: number, y: number, r: number) {
  const corners = [[0, 0, 0], [2 * r, 0, 4], [2 * r, 2 * r, 8], [0, 2 * r, 12]];
  return corners
    .flatMap(([dx, dy, start]) =>
      [4, 3, 2, 1].map((step) => {
        const k = start + step;
        const radius = k % 2 ? r * 0.7654 : r;
        const angle = (k * Math.PI) / 8;
        return `${round(x + dx + radius * Math.cos(angle))},${round(y + dy + radius * Math.sin(angle))}`;
      }),
    )
    .join(" ");
}

interface StarProps {
  size?: number;
  color?: string;
  className?: string;
}

export function Star({ size = 16, color = "currentColor", className }: StarProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" className={className} aria-hidden="true">
      <polygon points={starPoints(12, 12, 12)} fill={color} />
    </svg>
  );
}

const R = 40;
const COLS = 21;
const ROWS = 5;
const MID_COL = (COLS - 1) / 2;
const MID_ROW = (ROWS - 1) / 2;

// centre first, so the first documents land where people look
const SLOTS = Array.from({ length: COLS * ROWS }, (_, i) => ({ col: i % COLS, row: Math.floor(i / COLS) }))
  .sort((a, b) =>
    Math.hypot(a.col - MID_COL, (a.row - MID_ROW) * 1.4) - Math.hypot(b.col - MID_COL, (b.row - MID_ROW) * 1.4),
  );

const CROSSES = Array.from({ length: (COLS + 1) * (ROWS + 1) }, (_, i) => ({
  col: (i % (COLS + 1)) - 1,
  row: Math.floor(i / (COLS + 1)) - 1,
}));

/** Every document sets one star. Empty places stay as bare plaster. */
export function Mosaic({ documents }: { documents: DocumentItem[] }) {
  return (
    <svg
      viewBox={`0 0 ${COLS * R * 2} ${ROWS * R * 2}`}
      preserveAspectRatio="xMidYMid slice"
      className="block h-full w-full"
      role="img"
      aria-label={`Mosaic with ${documents.length} of its stars set, one for each document`}
    >
      {CROSSES.map(({ col, row }) => {
        const ring = Math.floor(Math.abs(col + 0.5 - MID_COL)) + Math.floor(Math.abs(row + 0.5 - MID_ROW));
        return (
          <polygon
            key={`${col},${row}`}
            points={crossPoints(col * 2 * R + R, row * 2 * R + R, R)}
            className={["fill-cross-1", "fill-cross-2", "fill-cross-3"][ring % 3]}
          />
        );
      })}
      {SLOTS.map(({ col, row }, i) => {
        const doc = documents[i];
        const cx = col * 2 * R + R;
        const cy = row * 2 * R + R;
        return (
          <g key={`${col},${row}`}>
            <polygon points={starPoints(cx, cy, R - 2)} className="fill-plaster" />
            <polygon points={starPoints(cx, cy, R * 0.5)} className="fill-none stroke-grout" strokeWidth={1.5} />
            {doc && (
              <g className="tile-set" style={{ animationDelay: `${Math.min(i, 20) * 45}ms` }}>
                <title>{doc.filename}</title>
                <polygon points={starPoints(cx, cy, R - 2)} fill={glazeFor(doc.id).tile} />
                <polygon points={starPoints(cx, cy, R * 0.5)} className="fill-plaster" />
                <polygon points={starPoints(cx, cy, R * 0.3)} fill={glazeFor(doc.id).tile} />
              </g>
            )}
          </g>
        );
      })}
    </svg>
  );
}
