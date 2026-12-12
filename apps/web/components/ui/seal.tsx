import type { CSSProperties } from "react";
import { sealOf } from "@/lib/seal";

const BARS = 64;
const INNER = 30;

/** Sigiliul semnăturii: un disc cu bare, ca un vinil. Aceeași semnătură arată la fel pe telefon și pe laptop. */
export function Seal({ signature, size = 168 }: { signature: string; size?: number }) {
  return (
    <svg className="bt-seal" viewBox="-60 -60 120 120" width={size} height={size} role="img" aria-label="Sigiliul desenat din semnătura digitală">
      <circle r={INNER - 4} className="bt-seal__disc" />
      {sealOf(signature, BARS).map((v, i) => (
        <g key={i} transform={`rotate(${(i / BARS) * 360})`}>
          <line y1={-INNER} y2={-(INNER + 5 + v * 22)} style={{ "--i": i } as CSSProperties} />
        </g>
      ))}
      <path className="bt-seal__check" d="M-9 1 L-2.5 7.5 L10 -6.5" pathLength={1} />
    </svg>
  );
}
