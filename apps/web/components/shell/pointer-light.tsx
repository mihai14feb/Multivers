"use client";

import { useEffect } from "react";

/**
 * Spune cardului de sub cursor unde e cursorul: lumina lui (--mx, --my) și, la cardul erou, înclinarea sculpturii (--tx, --ty).
 * Un singur ascultător pentru toată aplicația; stilurile sunt în bento.css.
 */
export function PointerLight() {
  useEffect(() => {
    if (!matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)").matches) return;
    let frame = 0;
    const onMove = (e: PointerEvent) => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        for (const card of document.elementsFromPoint(e.clientX, e.clientY)) {
          if (!(card instanceof HTMLElement) || !card.matches(".bt-card, .bt-hero")) continue;
          const box = card.getBoundingClientRect();
          const x = e.clientX - box.left;
          const y = e.clientY - box.top;
          card.style.setProperty("--mx", `${x}px`);
          card.style.setProperty("--my", `${y}px`);
          card.style.setProperty("--tx", (x / box.width - 0.5).toFixed(3));
          card.style.setProperty("--ty", (y / box.height - 0.5).toFixed(3));
        }
      });
    };
    document.addEventListener("pointermove", onMove, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("pointermove", onMove);
    };
  }, []);
  return null;
}
