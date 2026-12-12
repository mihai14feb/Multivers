import { expect, test } from "vitest";
import { isReleasable as releasable, unseenClips } from "./variants";

type Item = Omit<Parameters<typeof releasable>[0][number], "id">;
const isReleasable = (items: Item[]) => releasable(items.map((v, i) => ({ ...v, id: `v${i}` })), []);

const approved = { status: "ready", approval: "approved" } as const;
const rejected = { status: "ready", approval: "rejected" } as const;
const pending = { status: "ready", approval: "pending" } as const;
const rendering = { status: "processing", approval: "pending" } as const;
const failed = { status: "failed", approval: "pending" } as const;

test("se poate lansa când artistul a răspuns la tot și a aprobat ceva", () => {
  expect(isReleasable([approved, approved])).toBe(true);
  expect(isReleasable([approved, rejected])).toBe(true);
  expect(isReleasable([rejected, rejected])).toBe(false);
  expect(isReleasable([approved, pending])).toBe(false);
  expect(isReleasable([approved, rendering])).toBe(false);
  expect(isReleasable([])).toBe(false);
});

test("o variantă eșuată nu ține lansarea pe loc", () => {
  expect(isReleasable([approved, failed])).toBe(true);
  expect(isReleasable([failed])).toBe(false);
});

test("un clip făcut sau editat după aprobare cere iar răspunsul artistului", () => {
  const variants = [{ id: "a", ...approved }, { id: "r", ...rejected }];
  const clip = (variant_id: string, item: Item) => ({ variant_id, ...item });
  expect(releasable(variants, [clip("a", approved)])).toBe(true);
  expect(releasable(variants, [clip("a", pending)])).toBe(false);
  expect(releasable(variants, [clip("a", rendering)])).toBe(false);
  // Clipul unei variante respinse și cel eșuat nu intră în pachet.
  expect(unseenClips(variants, [clip("r", pending), clip("a", failed)])).toEqual([]);
});
