import { beforeEach, expect, test } from "vitest";
import { keyPenalty, mashupFit, toCamelot } from "./harmony";
import { currentBatch } from "./jobs";
import * as mock from "./mock-server";
import { loadMocks } from "./mocks";
import type { ApprovalDecision, ApprovalSubmit } from "./types";

const NOW = Date.parse("2026-12-12T14:20:00Z");
const TOKEN = loadMocks().approval.token;
let db: mock.Db;
beforeEach(() => {
  db = mock.createDb(NOW);
});

const answer = (token: string, decision: ApprovalDecision): ApprovalSubmit => ({
  decisions: mock.getApproval(db, token).items.map((i) => ({ variant_id: i.variant_id, decision })) as ApprovalSubmit["decisions"],
});

test("potrivirea reproduce scorurile din mashup_fits.json", () => {
  const tracks = loadMocks().tracks.map((t) => t.track);
  const find = (id: string) => tracks.find((t) => t.id === id)!;
  for (const fit of loadMocks().mashupFits) {
    expect(mashupFit(find(fit.track_a_id), find(fit.track_b_id))).toMatchObject({ score_pct: fit.score_pct, b_tempo_change_pct: fit.b_tempo_change_pct });
  }
});

test("roata Camelot", () => {
  expect(toCamelot("Fa minor")).toEqual({ hour: 4, minor: true });
  expect(toCamelot("Do major")).toEqual({ hour: 8, minor: false });
  expect(keyPenalty("Fa minor", "La♭ major")).toBe(0);
  expect(keyPenalty("Fa minor", null)).toBe(25);
});

test("karaoke e la 64 % la pornire și se termină singur", () => {
  mock.advance(db, NOW);
  const karaoke = () => db.variants.find((v) => v.id === "var_noapte_karaoke")!;
  expect(mock.getJob(db, "job_karaoke").progress).toBe(64);
  expect(karaoke().status).toBe("processing");
  mock.advance(db, NOW + 600_000);
  expect(mock.getJob(db, "job_karaoke").status).toBe("done");
  expect(karaoke().status).toBe("ready");
});

test("o piesă nouă: analiză, separare, variante, clipuri", () => {
  const track = mock.createTrack(db, { title: "Test", artist: "Artist", isrc: "RO-A12-26-00999", released_on: null, fileName: "a.wav", duration_sec: 200 }, NOW);
  const jobs = mock.startVariants(db, track.id, { types: ["sped_up", "karaoke"] }, NOW);
  expect(jobs.map((j) => j.kind)).toEqual(["variant", "clip", "variant", "clip"]);
  expect(currentBatch(mock.trackJobs(db, track.id)).length).toBeGreaterThanOrEqual(4);
  mock.advance(db, NOW + 60_000);
  expect(mock.trackJobs(db, track.id).every((j) => j.status === "done")).toBe(true);
  expect(mock.variantsOf(db, track.id).map((v) => [v.status, v.isrc, v.bpm])).toEqual([["ready", "RO-A12-26-01000", 154], ["ready", "RO-A12-26-01004", 128]]);
  expect(mock.clipsOf(db, track.id).every((c) => c.status === "ready")).toBe(true);
  expect(currentBatch(mock.trackJobs(db, track.id))).toEqual([]);
});

test("aprobarea se trimite o singură dată și ajunge la variante și clipuri", () => {
  const done = mock.submitApproval(db, TOKEN, answer(TOKEN, "approved"), NOW);
  expect(done.signature).toBeTruthy();
  const item = done.items[0]!;
  expect(db.variants.find((v) => v.id === item.variant_id)?.approval).toBe("approved");
  expect(db.clips.filter((c) => c.variant_id === item.variant_id).every((c) => c.approval === "approved")).toBe(true);
  expect(() => mock.submitApproval(db, TOKEN, answer(TOKEN, "approved"), NOW)).toThrow(/deja trimis/);
});

test("linkul expirat nu mai primește răspuns", () => {
  expect(() => mock.submitApproval(db, TOKEN, answer(TOKEN, "approved"), NOW + 30 * 86_400_000)).toThrow(/expirat/);
});

test("pachetul se exportă doar cu toate aprobările", () => {
  expect(() => mock.exportRelease(db, "trk_noapte", NOW)).toThrow(/răspunsul artistului/);
  mock.advance(db, NOW + 600_000);
  const { token } = mock.requestApproval(db, "trk_noapte", NOW + 600_000);
  mock.submitApproval(db, token, answer(token, "approved"), NOW + 600_000);
  mock.exportRelease(db, "trk_noapte", NOW + 600_000);
  mock.advance(db, NOW + 700_000);
  expect(mock.getRelease(db, "trk_noapte").package_key).toMatch(/\.zip$/);
});

test("un clip editat după aprobare oprește exportul până îl vede artistul", () => {
  const later = NOW + 600_000;
  const approveAll = (now: number) => {
    const { token } = mock.requestApproval(db, "trk_noapte", now);
    mock.submitApproval(db, token, answer(token, "approved"), now);
  };
  mock.advance(db, later);
  approveAll(later);
  const clip = mock.clipsOf(db, "trk_noapte")[0]!;
  mock.updateClip(db, clip.id, { caption_cta: "alt text" }, later);
  expect(() => mock.exportRelease(db, "trk_noapte", later)).toThrow(/1 clip făcut sau editat/);
  expect(mock.getRelease(db, "trk_noapte").checklist.find((c) => c.key === "approval")).toMatchObject({ done: false, detail: expect.stringMatching(/1 clip nevăzut de artist$/) });
  mock.advance(db, later + 600_000);
  approveAll(later + 600_000);
  expect(mock.exportRelease(db, "trk_noapte", later + 600_000).kind).toBe("release_export");
});

test("reglajele noi cer din nou aprobarea, și pentru clip", () => {
  const { params } = db.variants.find((v) => v.id === "var_noapte_sped_up")!;
  mock.updateVariant(db, "var_noapte_sped_up", { params: { ...params, tempo_pct: 10 } }, NOW);
  expect(db.clips.find((c) => c.variant_id === "var_noapte_sped_up")).toMatchObject({ status: "queued", approval: "pending" });
  mock.advance(db, NOW + 30_000);
  expect(db.variants.find((v) => v.id === "var_noapte_sped_up")).toMatchObject({ status: "ready", approval: "pending", bpm: 141 });
});

test("hook-ul are cel mult 60 de caractere, mashup-ul cere două piese", () => {
  expect(() => mock.updateClip(db, "clp_noapte_1", { hooks: [{ lang: "ro", text: "a".repeat(61) }] }, NOW)).toThrow(/60/);
  expect(() => mock.createMashup(db, { track_a_id: "trk_noapte", track_b_id: "trk_noapte" }, NOW)).toThrow(/două piese/);
});

test("linkul de aprobare are un token greu de ghicit, ca în contract", () => {
  expect(mock.requestApproval(db, "trk_noapte", NOW).token.length).toBeGreaterThanOrEqual(16);
});

test("reglajele din afara limitelor sunt refuzate", () => {
  const { params } = db.variants.find((v) => v.id === "var_noapte_sped_up")!;
  expect(() => mock.updateVariant(db, "var_noapte_sped_up", { params: { ...params, tempo_pct: 31 } }, NOW)).toThrow(/limitelor/);
});

test("„Fără Canvas” rămâne ales", () => {
  const { items } = mock.getRelease(db, "trk_noapte");
  const next = mock.updateRelease(db, "trk_noapte", { items: items.map((i) => ({ ...i, canvas_clip_id: null })) });
  expect(next.items.every((i) => i.canvas_clip_id === null)).toBe(true);
});

test("un clip gata după ce ai completat distribuitorul devine Canvas", () => {
  db.releases.delete("trk_noapte");
  const [clip, ...others] = db.clips.filter((c) => c.variant_id === "var_noapte_sped_up");
  db.clips = db.clips.filter((c) => !others.includes(c));
  const canvas = () => mock.getRelease(db, "trk_noapte").items.find((i) => i.variant_id === "var_noapte_sped_up")!.canvas_clip_id;
  clip!.status = "processing";
  mock.updateRelease(db, "trk_noapte", { distributor: "Distribuitor" });
  expect(canvas()).toBeNull();
  clip!.status = "ready";
  expect(canvas()).toBe(clip!.id);
});

test("fără ISRC, exportul spune exact ce lipsește", () => {
  const { id } = mock.createTrack(db, { title: "Test", artist: "Artist", isrc: null, released_on: null, fileName: "a.wav", duration_sec: 200 }, NOW);
  mock.startVariants(db, id, { types: ["sped_up"], generate_clips: false, hook_langs: ["ro"] }, NOW);
  mock.advance(db, NOW + 600_000);
  expect(() => mock.exportRelease(db, id, NOW + 600_000)).toThrow(/nu are ISRC/);
});

test("regenerarea unei variante păstrează clipul și textele editate", () => {
  const before = db.clips.length;
  mock.updateClip(db, "clp_noapte_1", { hooks: [{ lang: "ro", text: "textul meu" }] }, NOW);
  const { variant_id } = db.clips.find((c) => c.id === "clp_noapte_1")!;
  const { type } = db.variants.find((v) => v.id === variant_id)!;
  mock.startVariants(db, "trk_noapte", { types: [type], generate_clips: true, hook_langs: ["ro"] }, NOW);
  expect(db.clips.length).toBe(before);
  expect(db.clips.find((c) => c.id === "clp_noapte_1")).toMatchObject({ status: "queued", hooks: [{ lang: "ro", text: "textul meu" }] });
});

test("o cerere nouă păstrează deciziile luate, iar fără răspuns nimic nu revine în așteptare", () => {
  const [first, second] = mock.requestApproval(db, "trk_noapte", NOW).items.filter((i) => i.decision === "approved");
  const next = mock.requestApproval(db, "trk_noapte", NOW);
  expect(mock.currentApproval(db, "trk_noapte").token).toBe(next.token);
  mock.submitApproval(db, next.token, { decisions: [{ variant_id: first!.variant_id, decision: "rejected" }] }, NOW);
  expect(db.variants.find((v) => v.id === first!.variant_id)?.approval).toBe("rejected");
  expect(db.variants.find((v) => v.id === second!.variant_id)?.approval).toBe("approved");
});

test("ISRC-ul adăugat după încărcare ajunge la variante și deblochează pachetul", () => {
  const { id } = mock.createTrack(db, { title: "Test", artist: "Artist", isrc: null, released_on: null, fileName: "a.wav", duration_sec: 200 }, NOW);
  expect(() => mock.currentApproval(db, id)).toThrow(/nu are încă o cerere/);
  mock.startVariants(db, id, { types: ["sped_up"], generate_clips: false, hook_langs: ["ro"] }, NOW);
  mock.advance(db, NOW + 600_000);
  expect(mock.getRelease(db, id).items).toHaveLength(0);
  mock.updateTrack(db, id, { isrc: "RO-B34-26-00100", title: "Titlu nou" }, NOW);
  expect(mock.getRelease(db, id).items[0]).toMatchObject({ isrc: "RO-B34-26-00101", title_at_distributor: "Titlu nou (Sped Up)" });
  expect(() => mock.updateTrack(db, id, { isrc: "greșit" }, NOW)).toThrow(/isrc/);
  expect(() => mock.updateTrack(db, id, { title: null }, NOW)).toThrow(/nu pot rămâne goale/);
});

test("variantele respinse ies din pachet, iar cele aprobate pot pleca", () => {
  const { id } = mock.createTrack(db, { title: "Test", artist: "Artist", isrc: "RO-B34-26-00200", released_on: null, fileName: "a.wav", duration_sec: 200 }, NOW);
  mock.startVariants(db, id, { types: ["sped_up", "bass_boost"], generate_clips: false, hook_langs: ["ro"] }, NOW);
  const later = NOW + 600_000;
  mock.advance(db, later);
  const answer = (decisions: ("approved" | "rejected")[]) => {
    const { token, items } = mock.requestApproval(db, id, later);
    mock.submitApproval(db, token, { decisions: decisions.map((decision, i) => ({ variant_id: items[i]!.variant_id, decision })) as ApprovalSubmit["decisions"] }, later);
  };
  answer(["approved"]);
  expect(() => mock.exportRelease(db, id, later)).toThrow(/1 variantă așteaptă/);
  answer(["approved", "rejected"]);
  const release = mock.getRelease(db, id);
  expect(release.items.map((i) => i.approval)).toEqual(["approved"]);
  expect(release.checklist.find((c) => c.key === "approval")).toMatchObject({ done: true, detail: "1 / 1 · 1 respinsă, în afara pachetului" });
  expect(mock.exportRelease(db, id, later).kind).toBe("release_export");
  answer(["rejected", "rejected"]);
  expect(() => mock.exportRelease(db, id, later)).toThrow(/a respins toate variantele/);
});
