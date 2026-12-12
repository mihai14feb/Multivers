import { expect, test } from "vitest";
import { currentBatch } from "./jobs";
import type { Job } from "./types";

const job = (id: string, status: Job["status"], created_at: string): Job => ({
  id, kind: "variant", status, step: null, progress: 0, error: null, track_id: "trk_a", target_id: null, created_at, updated_at: created_at,
});

test("lotul are job-urile active și pe cele pornite odată cu ele", () => {
  const ids = currentBatch([
    job("job_vechi_blocat", "running", "2026-12-12T10:00:00Z"),
    job("job_alt_lot", "done", "2026-12-12T11:00:00Z"),
    job("job_gata", "done", "2026-12-12T12:00:00Z"),
    job("job_activ", "running", "2026-12-12T12:00:01Z"),
  ]).map((j) => j.id);
  expect(ids).toEqual(["job_vechi_blocat", "job_gata", "job_activ"]);
});

test("fără job-uri active nu e niciun lot", () => {
  expect(currentBatch([job("job_gata", "done", "2026-12-12T12:00:00Z")])).toEqual([]);
});
