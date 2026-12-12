import { execFile } from "node:child_process";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";

export const dynamic = "force-dynamic";

const REPO = path.resolve(process.cwd(), "../..");
const FILES = ["data/radar/protectie.json", "workers/radar/fixtures/protectie/raport.json"];
const VENV = [".venv/Scripts/python.exe", ".venv/bin/python"].map((p) => path.join(REPO, p)).find((p) => existsSync(p));
const PYTHON = process.env.MULTIVERS_PYTHON ?? VENV ?? (process.platform === "win32" ? "python" : "python3");

export async function GET() {
  for (const file of FILES) {
    const text = await readFile(path.join(REPO, file), "utf8").catch(() => null);
    if (text) return new Response(text, { headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  return Response.json({ samples: {} });
}

function args(body: Record<string, unknown>): string[] | null {
  const { track_id, ref_id, youtube_id, action, by } = body;
  if (by !== "artist" && by !== "label") return null;
  if (typeof youtube_id === "string" && /^[\w-]{6,32}$/.test(youtube_id) && typeof action === "string" && ["licenta", "eliminare", "venituri", "rezolvat"].includes(action))
    return ["decizie", youtube_id, action, "--de", by];
  if (typeof track_id === "string" && /^trk_\w+$/.test(track_id) && typeof ref_id === "string" && /^mst_\w+$/.test(ref_id))
    return ["licenta", track_id, ref_id, "--de", by];
  return null;
}

export async function POST(req: Request) {
  const cmd = args((await req.json().catch(() => ({}))) as Record<string, unknown>);
  if (!cmd) return Response.json({ message: "Cerere greșită." }, { status: 400 });
  const env = { ...process.env, PYTHONPATH: [path.join(REPO, "workers/radar"), process.env.PYTHONPATH].filter(Boolean).join(path.delimiter), PYTHONIOENCODING: "utf-8" };
  const error = await new Promise<string | null>((done) =>
    execFile(PYTHON, ["-m", "multivers_radar.protectie", ...cmd], { cwd: REPO, env, timeout: 30_000 }, (e, _out, err) =>
      done(e ? (err.trim().split("\n").pop() ?? e.message) : null)));
  if (error) return Response.json({ message: `Nu s-a semnat: ${error}` }, { status: 500 });
  return GET();
}
