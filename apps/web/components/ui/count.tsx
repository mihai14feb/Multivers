"use client";

import { useEffect, useRef, useState } from "react";

const MS = 900;

/** O cifră care urcă până la valoarea ei. Cititoarele de ecran primesc direct valoarea finală. */
export function Count({ value, format = String }: { value: number; format?: (n: number) => string }) {
  const [shown, setShown] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    const start = from.current;
    const done = () => {
      from.current = value;
      setShown(value);
    };
    if (start === value || matchMedia("(prefers-reduced-motion: reduce)").matches) return done();
    let frame = 0;
    const begun = performance.now();
    const tick = (now: number) => {
      const part = Math.max(0, Math.min(1, (now - begun) / MS));
      if (part === 1) return done();
      from.current = start + (value - start) * (1 - (1 - part) ** 4);
      setShown(Math.round(from.current));
      frame = requestAnimationFrame(tick);
    };
    tick(begun);
    // Într-o filă ascunsă cadrele nu vin: valoarea corectă ajunge oricum.
    const safety = setTimeout(done, MS + 200);
    return () => {
      cancelAnimationFrame(frame);
      clearTimeout(safety);
    };
  }, [value]);
  return <><span aria-hidden="true">{format(shown)}</span><span className="mv-hidden">{format(value)}</span></>;
}
