import { spawn } from "node:child_process";
import { delimiter, resolve } from "node:path";

const task = process.argv[2];
const allowedTasks = new Set(["build", "dev", "lint", "test", "typecheck"]);

if (!allowedTasks.has(task)) {
  console.error(`Unsupported turbo task: ${task ?? "<missing>"}`);
  process.exit(1);
}

const turboCommand = process.platform === "win32" ? "turbo.CMD" : "turbo";
const pathKey = process.platform === "win32" ? "Path" : "PATH";
const currentPath = process.env[pathKey] ?? process.env.PATH ?? "";
const localBin = resolve("scripts", "bin");
const child = spawn(`${turboCommand} ${task}`, {
  cwd: process.cwd(),
  env: {
    ...process.env,
    [pathKey]: [localBin, currentPath].filter(Boolean).join(delimiter),
    pnpm_config_verify_deps_before_run: "warn",
  },
  shell: true,
  stdio: "inherit",
});

child.on("exit", (code, signal) => {
  if (signal) {
    console.error(`turbo ${task} terminated by ${signal}`);
    process.exit(1);
  }
  process.exit(code ?? 1);
});
