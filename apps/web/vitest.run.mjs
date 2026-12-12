// Pornește vitest din folderul scris cu litera discului mare. Terminalul din VS Code folosește uneori „c:\”,
// iar vitest s-ar încărca atunci de două ori („Vitest failed to find the current suite”).
import { spawnSync } from "node:child_process";
import path from "node:path";

const root = import.meta.dirname.replace(/^[a-z]:/, (drive) => drive.toUpperCase());
const cli = path.join(root, "node_modules/vitest/vitest.mjs");
const { status } = spawnSync(process.execPath, [cli, "run", ...process.argv.slice(2)], { cwd: root, stdio: "inherit" });
process.exit(status ?? 1);
