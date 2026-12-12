import { expect, test } from "vitest";
import { isReleasable } from "./variants";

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
