/** Citirea antetului WAV/FLAC și scrierea unui WAV PCM pe 16 biți. Fără dependențe. */

export interface AudioInfo {
  format: "WAV" | "FLAC";
  sampleRate: number;
  bits: number;
  channels: number;
  durationSec: number;
}

/** Îi ajung primii KB din fișier. `totalBytes` e mărimea întregului fișier. */
export function readAudioInfo(head: ArrayBuffer, totalBytes: number): AudioInfo | null {
  if (head.byteLength < 12) return null;
  const view = new DataView(head);
  const tag = (o: number) => String.fromCharCode(view.getUint8(o), view.getUint8(o + 1), view.getUint8(o + 2), view.getUint8(o + 3));
  if (tag(0) === "fLaC") return readFlac(view);
  if (tag(0) !== "RIFF" || tag(8) !== "WAVE") return null;

  let offset = 12;
  let fmt: { sampleRate: number; bits: number; channels: number; byteRate: number } | null = null;
  while (offset + 8 <= view.byteLength) {
    const id = tag(offset);
    const size = view.getUint32(offset + 4, true);
    if (id === "fmt " && offset + 24 <= view.byteLength) {
      fmt = {
        channels: view.getUint16(offset + 10, true),
        sampleRate: view.getUint32(offset + 12, true),
        byteRate: view.getUint32(offset + 16, true),
        bits: view.getUint16(offset + 22, true),
      };
    } else if (id === "data" && fmt && fmt.byteRate > 0) {
      const bytes = Math.min(size, totalBytes - offset - 8);
      return { format: "WAV", sampleRate: fmt.sampleRate, bits: fmt.bits, channels: fmt.channels, durationSec: bytes / fmt.byteRate };
    }
    offset += 8 + size + (size % 2);
  }
  return null;
}

/** STREAMINFO e mereu primul bloc: 20 biți frecvența, 3 canale, 5 biți pe eșantion, 36 numărul de eșantioane. */
function readFlac(view: DataView): AudioInfo | null {
  if (view.byteLength < 26) return null;
  const packed = view.getUint32(18);
  const sampleRate = packed >>> 12;
  if (sampleRate === 0) return null;
  const samples = (packed & 0xf) * 2 ** 32 + view.getUint32(22);
  return {
    format: "FLAC",
    sampleRate,
    channels: ((packed >>> 9) & 0x7) + 1,
    bits: ((packed >>> 4) & 0x1f) + 1,
    durationSec: samples / sampleRate,
  };
}

export function encodeWav(channels: Float32Array[], sampleRate: number): Blob {
  const count = channels.length;
  const frames = channels[0]?.length ?? 0;
  const buffer = new ArrayBuffer(44 + frames * count * 2);
  const view = new DataView(buffer);
  const text = (o: number, s: string) => [...s].forEach((c, i) => view.setUint8(o + i, c.charCodeAt(0)));
  text(0, "RIFF");
  view.setUint32(4, buffer.byteLength - 8, true);
  text(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, count, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * count * 2, true);
  view.setUint16(32, count * 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, frames * count * 2, true);
  const pcm = new Int16Array(buffer, 44);
  for (let c = 0; c < count; c++) {
    const data = channels[c]!;
    for (let i = 0; i < frames; i++) pcm[i * count + c] = Math.max(-1, Math.min(1, data[i]!)) * 32767;
  }
  return new Blob([buffer], { type: "audio/wav" });
}

/** Vârfurile formei de undă, normalizate la 0–1. */
export function peaks(data: Float32Array, bars: number): number[] {
  const out: number[] = [];
  const size = data.length / bars;
  for (let b = 0; b < bars; b++) {
    const from = Math.floor(b * size);
    const to = Math.max(from + 1, Math.floor((b + 1) * size));
    const stride = Math.max(1, Math.floor((to - from) / 400));
    let sum = 0;
    let n = 0;
    for (let i = from; i < to && i < data.length; i += stride, n++) sum += data[i]! * data[i]!;
    out.push(Math.sqrt(sum / Math.max(1, n)));
  }
  const max = Math.max(...out, 1e-6);
  return out.map((v) => v / max);
}
