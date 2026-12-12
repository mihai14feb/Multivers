import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@contracts": path.resolve(__dirname, "../../packages/contracts"), "@": path.resolve(__dirname) } },
  test: { include: ["lib/**/*.test.ts"] },
});
