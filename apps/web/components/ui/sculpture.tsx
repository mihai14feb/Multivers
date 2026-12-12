"use client";

import { useEffect, useRef } from "react";
import { coverFor } from "@/lib/covers";
import { paletteAt, parseHex, useReducedMotion, type Rgb } from "@/lib/motion";
import type { VariantParams } from "@/lib/types";

const RIBBONS = 17;
const POINTS = 22;
const FPS = 30;
const TAU = Math.PI * 2;

interface SculptureProps {
  /** Din piesă se alege paleta, aceeași cu a copertei. */
  trackId: string;
  /** Reglajele variantei îi schimbă mișcarea: tempo-ul viteza, reverbul ecoul, basul amplitudinea. */
  params?: VariantParams;
  /** Cât de tare sună acum, 0–1. Fără sunet, sculptura doar respiră. */
  level?: () => number;
}

/**
 * Sculptura sonoră: benzi colorate într-o formă moale, desenate pe canvas.
 * Volumul trece din bandă în bandă, ca o undă. Se oprește când nu se vede și nu se mișcă la „reducere mișcare”.
 */
export function Sculpture({ trackId, params, level }: SculptureProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const reduced = useReducedMotion();
  const tone = coverFor(trackId);
  const live = useRef({ params, level });
  useEffect(() => {
    live.current = { params, level };
  });

  const colors = useRef<{ now: Rgb[]; want: Rgb[]; ink: Rgb } | null>(null);
  useEffect(() => {
    const css = getComputedStyle(canvas.current!.parentElement!);
    const read = (name: string) => parseHex(css.getPropertyValue(name));
    const want = [1, 2, 3, 4, 5].map((i) => read(`--tone-${i}`));
    colors.current = { now: colors.current?.now ?? want, want, ink: read("--tone-ink") };
  }, [tone]);

  useEffect(() => {
    const el = canvas.current!;
    const ctx = el.getContext("2d")!;
    let size = 0;
    const measure = () => {
      const px = Math.round(el.clientWidth * Math.min(1.5, devicePixelRatio || 1));
      if (px && px !== size) el.width = el.height = size = px;
    };
    const history = new Float32Array(160);
    let head = 0;
    let smooth = 0;
    let clock = 0;
    let speed = 1;
    let swell = 1;
    let echo = 2;

    const draw = () => {
      const palette = colors.current;
      if (!size || !palette) return;
      palette.now = palette.now.map((c, i) => c.map((v, k) => v + (palette.want[i]![k]! - v) * 0.08) as Rgb);
      paint(ctx, size, clock, palette.now, palette.ink, swell, (i) => history[(head - Math.round(i * echo) + history.length * 4) % history.length]!);
    };
    const step = (seconds: number) => {
      const { params: p, level: read } = live.current;
      speed += (1 + ((p?.tempo_pct ?? 0) / 100) * 2.4 - speed) * 0.06;
      swell += (1 + (p?.bass_db ?? 0) / 10 - swell) * 0.06;
      echo += (1.4 + ((p?.reverb_mix_pct ?? 0) / 100) * 5 - echo) * 0.06;
      const loud = read?.() ?? 0;
      // Urcă repede, coboară încet: așa se vede lovitura.
      smooth += (loud - smooth) * (loud > smooth ? 0.55 : 0.14);
      clock += seconds * speed * (0.55 + smooth * 0.9);
      head = (head + 1) % history.length;
      history[head] = smooth;
    };

    measure();
    const resize = new ResizeObserver(() => {
      measure();
      draw();
    });
    resize.observe(el);
    draw();
    if (reduced) return () => resize.disconnect();

    let frame = 0;
    let last = 0;
    let seen = true;
    const loop = (now: number) => {
      frame = requestAnimationFrame(loop);
      if (now - last < 1000 / FPS - 2) return;
      step(Math.min(0.1, (now - last) / 1000));
      last = now;
      draw();
    };
    const sync = () => {
      cancelAnimationFrame(frame);
      if (seen && document.visibilityState === "visible") {
        last = performance.now();
        frame = requestAnimationFrame(loop);
      }
    };
    const watch = new IntersectionObserver(([entry]) => {
      seen = entry!.isIntersecting;
      sync();
    });
    watch.observe(el);
    document.addEventListener("visibilitychange", sync);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      watch.disconnect();
      document.removeEventListener("visibilitychange", sync);
    };
  }, [reduced]);

  return <span className="bt-sculpt" data-tone={tone} aria-hidden="true"><canvas ref={canvas} /></span>;
}

const css = (c: Rgb, alpha = 1) => `rgb(${c.map(Math.round).join(" ")} / ${alpha})`;
const mix = (a: Rgb, b: Rgb, part: number) => a.map((v, i) => v + (b[i]! - v) * part) as Rgb;
const WHITE: Rgb = [255, 255, 255];

function paint(ctx: CanvasRenderingContext2D, size: number, t: number, palette: Rgb[], ink: Rgb, swell: number, levelAt: (ribbon: number) => number) {
  const now = levelAt(0);
  const r = size * (0.4 + now * 0.035);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, size, size);
  ctx.translate(size / 2, size / 2);

  const halo = ctx.createRadialGradient(0, 0, r * 0.6, 0, 0, size / 2);
  halo.addColorStop(0, css(palette[3]!, 0.34 + now * 0.3));
  halo.addColorStop(0.55, css(palette[4]!, 0.12 + now * 0.12));
  halo.addColorStop(1, css(palette[4]!, 0));
  ctx.fillStyle = halo;
  ctx.fillRect(-size / 2, -size / 2, size, size);

  ctx.save();
  ctx.beginPath();
  for (let k = 0; k <= 72; k++) {
    const a = (k / 72) * TAU;
    const wobble = 1 + 0.055 * Math.sin(a * 3 + t * 0.7) + 0.035 * Math.sin(a * 5 - t * 1.1) + 0.03 * now * Math.sin(a * 8 + t * 2);
    ctx.lineTo(Math.cos(a) * r * wobble, Math.sin(a) * r * wobble * 0.94);
  }
  ctx.closePath();
  ctx.clip();
  ctx.fillStyle = css(ink);
  ctx.fillRect(-size / 2, -size / 2, size, size);

  ctx.rotate(-0.34 + 0.06 * Math.sin(t * 0.21));
  ctx.lineJoin = "round";
  const gap = (2.5 * r) / RIBBONS;
  const xs = Array.from({ length: POINTS }, (_, k) => -1.25 + (2.5 * k) / (POINTS - 1));
  for (let i = 0; i < RIBBONS; i++) {
    const loud = levelAt(i);
    const y0 = -1.25 * r + gap * (i + 0.5);
    const line = xs.map((x) => {
      const slow = 0.15 * Math.sin(x * 2.3 + t * 0.62 + i * 0.16) + 0.075 * Math.sin(x * 4.4 - t * 0.85 + i * 0.3);
      const beat = loud * swell * 0.13 * Math.sin(x * 7.5 + t * 2.2 - i * 0.55);
      return y0 + r * (slow * swell + beat);
    });
    const trace = (shift: number, color: string, width: number) => {
      ctx.beginPath();
      ctx.moveTo(xs[0]! * r, line[0]! + shift);
      for (let k = 1; k < POINTS - 1; k++) ctx.quadraticCurveTo(xs[k]! * r, line[k]! + shift, ((xs[k]! + xs[k + 1]!) / 2) * r, (line[k]! + line[k + 1]!) / 2 + shift);
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.stroke();
    };
    const color = paletteAt(palette, i / (RIBBONS - 1));
    trace(gap * 0.3, css(mix(color, ink, 0.72)), gap * 1.5);
    trace(0, css(mix(color, ink, 0.14 - loud * 0.14)), gap * 0.98);
    trace(-gap * 0.26, css(mix(color, WHITE, 0.42 + loud * 0.3), 0.75), gap * 0.16);
  }
  ctx.rotate(0);

  // Volum: lumină sus-stânga, umbră pe margine.
  const shade = ctx.createRadialGradient(-r * 0.28, -r * 0.34, r * 0.1, 0, 0, r * 1.12);
  shade.addColorStop(0, css(WHITE, 0.2));
  shade.addColorStop(0.35, css(WHITE, 0));
  shade.addColorStop(0.62, css(ink, 0));
  shade.addColorStop(1, css(ink, 0.82));
  ctx.fillStyle = shade;
  ctx.fillRect(-size, -size, size * 2, size * 2);
  ctx.restore();
}
