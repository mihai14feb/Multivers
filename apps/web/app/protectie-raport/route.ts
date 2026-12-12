import { readFile } from "node:fs/promises";
import path from "node:path";

export const dynamic = "force-dynamic";

const REPO = path.resolve(process.cwd(), "../..");
const FILES = ["data/radar/protectie.json", "workers/radar/fixtures/protectie/raport.json"];

export async function GET() {
  for (const file of FILES) {
    const text = await readFile(path.join(REPO, file), "utf8").catch(() => null);
    if (text) return new Response(text, { headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  return Response.json({ samples: {} });
}
