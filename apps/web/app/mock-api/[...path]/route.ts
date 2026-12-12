import type { NextRequest } from "next/server";
import { USES_MOCKS } from "@/lib/api";
import * as mock from "@/lib/mock-server";
import type { Job, JobEvent } from "@/lib/types";
import { readAudioInfo } from "@/lib/wav";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ path: string[] }> };

async function body<T>(req: NextRequest): Promise<T> {
  const value: unknown = await req.json().catch(() => null);
  if (!value || typeof value !== "object") throw new mock.ApiProblem(422, "invalid", "Cererea nu are un corp JSON valid.");
  return value as T;
}

const toEvent = (job: Job): JobEvent => ({ job_id: job.id, status: job.status, step: job.step, progress: job.progress, error: job.error });

/** Ca în API: evenimente `job`, fiecare un JobEvent; fluxul se închide la `done` sau `failed`. */
function jobEvents(id: string, signal: AbortSignal): Response {
  const db = mock.getDb();
  mock.getJob(db, id);
  const encoder = new TextEncoder();
  let timer: ReturnType<typeof setInterval> | undefined;
  const stop = () => clearInterval(timer);
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      let last = "";
      const send = () => {
        mock.advance(db, Date.now());
        const job = mock.getJob(db, id);
        const data = JSON.stringify(toEvent(job));
        if (data !== last) controller.enqueue(encoder.encode(`event: job\ndata: ${data}\n\n`));
        last = data;
        if (job.status === "done" || job.status === "failed") {
          stop();
          controller.close();
        }
      };
      timer = setInterval(send, 250);
      send();
      signal.addEventListener("abort", stop);
    },
    cancel: stop,
  });
  return new Response(stream, { headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache, no-transform" } });
}

async function upload(req: NextRequest, now: number): Promise<Response> {
  const form = await req.formData();
  const text = (key: string) => {
    const value = form.get(key);
    return typeof value === "string" && value.trim() ? value.trim() : null;
  };
  const master = form.get("master");
  if (!(master instanceof File) || master.size === 0) throw new mock.ApiProblem(400, "empty_file", "Fișierul e gol. Alege din nou masterul.");
  const info = readAudioInfo(await master.slice(0, 65_536).arrayBuffer(), master.size);
  const track = mock.createTrack(mock.getDb(), {
    title: text("title") ?? "", artist: text("artist") ?? "", isrc: text("isrc"), released_on: text("released_on"),
    fileName: master.name, duration_sec: info && Math.round(info.durationSec),
  }, now);
  return Response.json(track, { status: 201 });
}

async function footage(req: NextRequest, id: string, now: number): Promise<Response> {
  const files = (await req.formData()).getAll("files").filter((f): f is File => f instanceof File);
  if (files.length === 0 || files.some((f) => f.size === 0)) throw new mock.ApiProblem(400, "empty_file", "Fișierul e gol. Alege din nou clipul.");
  return Response.json(mock.addFootage(mock.getDb(), id, files.map((f) => f.name), now));
}

async function handle(req: NextRequest, { params }: Context): Promise<Response> {
  // Cu API-ul real, serverul de test nu există.
  if (!USES_MOCKS) return new Response(null, { status: 404 });
  const [root, id = "", sub, leaf] = (await params).path;
  const db = mock.getDb();
  const now = Date.now();
  const query = req.nextUrl.searchParams;
  const route = [req.method, root, root === "mashups" ? id : id && ":id", sub, leaf].filter(Boolean).join(" ");

  try {
    mock.advance(db, now);
    switch (route) {
      case "GET health": return Response.json({ ok: true, redis: false, claude: false, semnaturi_ml_dsa: false });
      case "GET tracks": return Response.json(mock.listTracks(db));
      case "POST tracks": return await upload(req, now);
      case "GET tracks :id": return Response.json(mock.getTrack(db, id));
      case "PATCH tracks :id": return Response.json(mock.updateTrack(db, id, await body(req), now));
      case "POST tracks :id footage": return await footage(req, id, now);
      case "GET tracks :id jobs": return Response.json(mock.trackJobs(db, id));
      case "GET tracks :id variants": return Response.json(mock.variantsOf(db, id));
      case "POST tracks :id variants": return Response.json(mock.startVariants(db, id, await body(req), now), { status: 202 });
      case "GET variants :id": return Response.json(mock.getVariant(db, id));
      case "GET clips :id": return Response.json(mock.getClip(db, id));
      case "PATCH variants :id": return Response.json(mock.updateVariant(db, id, await body(req), now), { status: 202 });
      case "GET tracks :id clips": return Response.json(mock.clipsOf(db, id));
      case "PATCH clips :id": return Response.json(mock.updateClip(db, id, await body(req), now));
      case "POST clips :id hooks": return Response.json(mock.newHooks(db, id, now));
      case "GET jobs :id": return Response.json(mock.getJob(db, id));
      case "GET jobs :id events": return jobEvents(id, req.signal);
      case "POST tracks :id approval": return Response.json(mock.requestApproval(db, id, now), { status: 201 });
      case "GET tracks :id approval": return Response.json(mock.currentApproval(db, id));
      case "GET approvals :id": return Response.json(mock.getApproval(db, id));
      case "POST approvals :id": return Response.json(mock.submitApproval(db, id, await body(req), now));
      case "GET radar": return Response.json(mock.listRadar(db, query.get("track_id"), query.get("status")));
      case "POST radar :id action": return Response.json(mock.radarAction(db, id, (await body<{ action: never }>(req)).action));
      case "POST tracks :id radar scan": return Response.json(mock.scanRadar(db, id, now), { status: 202 });
      case "GET goldmine": return Response.json(mock.goldmine(db));
      case "GET mashups fits":
        if (!query.get("track_a_id")) throw new mock.ApiProblem(422, "invalid", "Câmpul „track_a_id” lipsește. Corectează-l și trimite din nou.");
        return Response.json(mock.mashupFits(db, query.get("track_a_id") ?? ""));
      case "POST mashups": return Response.json(mock.createMashup(db, await body(req), now), { status: 202 });
      case "GET tracks :id release": return Response.json(mock.getRelease(db, id));
      case "PATCH tracks :id release": return Response.json(mock.updateRelease(db, id, await body(req)));
      case "POST tracks :id release export": return Response.json(mock.exportRelease(db, id, now), { status: 202 });
      default: throw new mock.ApiProblem(404, "not_found", "Datele de test nu au fișiere audio, video sau arhive. Acestea vin din API.");
    }
  } catch (e) {
    if (e instanceof mock.ApiProblem) return Response.json({ error: e.error, message: e.message }, { status: e.status });
    throw e;
  }
}

export { handle as GET, handle as PATCH, handle as POST };
