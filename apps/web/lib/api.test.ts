import { afterEach, expect, it, vi } from "vitest";
import { api } from "./api";

const lost = () => new Response("Internal Server Error", { status: 500, headers: { "Content-Type": "text/plain" } });
const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
const answer = (...responses: Response[]) => {
  const fetch = vi.fn<(url: string) => Promise<Response>>();
  responses.forEach((r) => fetch.mockResolvedValueOnce(r));
  vi.stubGlobal("fetch", fetch);
  return fetch;
};
afterEach(() => vi.unstubAllGlobals());

it("repetă o dată citirea pierdută între Next și API", async () => {
  const fetch = answer(lost(), ok([]));
  await expect(api.tracks()).resolves.toEqual([]);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("nu repetă cererile care schimbă ceva", async () => {
  const fetch = answer(lost(), ok({}));
  await expect(api.requestApproval("trk_x")).rejects.toThrow("500");
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("arată mesajul API-ului, fără să repete", async () => {
  const fetch = answer(new Response(JSON.stringify({ message: "Ceva anume." }), { status: 500, headers: { "Content-Type": "application/json" } }));
  await expect(api.tracks()).rejects.toThrow("Ceva anume.");
  expect(fetch).toHaveBeenCalledTimes(1);
});
