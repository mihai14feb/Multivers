import { describe, expect, it } from "vitest";
import { atStake, clonedViews, evidence, lostEur, prioritize, samplesByRisk, statusOf, unlicensed, type Clone, type Protection } from "./protection";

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
  it("pune întâi cazurile noi, apoi pe cele care costă mai mult", () => {
    const a = { ...clone("clona", 10), youtube_id: "a" };
    const b = { ...clone("clona", 900), youtube_id: "b", status: "rezolvat" as const };
    const c = { ...clone("suspect", 500), youtube_id: "c" };
    expect(prioritize([a, b, c]).map((x) => x.youtube_id)).toEqual(["c", "a", "b"]);
  });
  it("banii în joc vin doar din clonele sigure nerezolvate", () => {
    expect(lostEur(412_300)).toBe(412);
    expect(atStake([clone("clona", 2000), clone("suspect", 5000), { ...clone("clona", 3000), status: "rezolvat" }])).toBe(2);
  });
  it("starea cazului", () => {
    expect(statusOf(clone("clona", 1))).toBe("nou");
    expect(statusOf({ ...clone("clona", 1), status: "trimis" })).toBe("trimis");
  });
  it("sample-urile fără licență și mai lungi vin primele", () => {
    const s = (licensed: boolean, start_sec: number, end_sec: number) => ({ licensed, start_sec, end_sec });
    expect(samplesByRisk([s(true, 0, 20), s(false, 0, 5), s(false, 0, 9)])).toEqual([s(false, 0, 9), s(false, 0, 5), s(true, 0, 20)]);
  });
});
