import { describe, expect, it } from "vitest";
import { clonedViews, evidence, unlicensed, type Clone, type Protection } from "./protection";

const clone = (verdict: Clone["verdict"], views: number): Clone => ({
  youtube_id: "x", url: "https://youtu.be/x", title: "T", channel: "@c", views, score: 80, verdict, reasons: ["AI"], catalog_track_id: null,
});

describe("protecție", () => {
  it("adună doar vizualizările clonelor sigure", () => {
    expect(clonedViews([clone("clona", 10), clone("suspect", 5), clone("clona", 7)])).toBe(17);
    expect(clonedViews(undefined)).toBe(0);
  });
  it("păstrează doar fragmentele fără licență", () => {
    const base = { ref_id: "r", title: "R", artist: "A", start_sec: 1, end_sec: 9, ref_start_sec: 0, pct: 80 };
    const check = { checked_at: "", duration_sec: 100, library_size: 2, items: [{ ...base, licensed: true }, { ...base, licensed: false }] };
    expect(unlicensed(check)).toHaveLength(1);
    expect(unlicensed(undefined)).toEqual([]);
  });
  it("dovada leagă videoul de catalogul semnat", () => {
    const signature = { algorithm: "ML-DSA-65", key_id: "k", message: "m", signature: "s", verified: true, signed_at: "" };
    const report: Protection = { artist: "A", catalog: [{ track_id: "trk_a", title: "A" }], signature, samples: {} };
    const proof = evidence(report, clone("clona", 3));
    expect(proof.catalog_signature?.key_id).toBe("k");
    expect(proof.official_catalog).toHaveLength(1);
    expect(proof.verdict).toBe("Clonă AI probabilă");
  });
});
