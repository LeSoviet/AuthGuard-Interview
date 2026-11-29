#!/usr/bin/env node
// Dev launcher: frees the target port, then starts the API or the web app.
// Usage: node scripts/serve.mjs api|web
// Optional: PORT=8010 node scripts/serve.mjs api

import { execFileSync, spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const target = process.argv[2];

if (target !== "api" && target !== "web") {
  console.error("usage: node scripts/serve.mjs api|web");
  process.exit(1);
}

const defaultPort = target === "api" ? 8000 : 3000;
const port = Number(process.env.PORT || defaultPort);
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  console.error(`invalid PORT: ${process.env.PORT}`);
  process.exit(1);
}

const isWindows = process.platform === "win32";

function listeningPids() {
  if (isWindows) {
    const query = [
      `Get-NetTCPConnection -LocalPort ${port} -State Listen`,
      "-ErrorAction SilentlyContinue",
      "| Select-Object -ExpandProperty OwningProcess -Unique",
    ].join(" ");
    try {
      const out = execFileSync("powershell.exe", ["-NoProfile", "-Command", query], {
        encoding: "utf8",
      });
      return out
        .split(/\r?\n/)
        .map((line) => Number(line.trim()))
        .filter((pid) => Number.isInteger(pid) && pid > 4);
    } catch {
      const out = execFileSync("netstat", ["-ano"], { encoding: "utf8" });
      const pids = out
        .split(/\r?\n/)
        .filter((line) => line.includes(`:${port}`) && /LISTENING/i.test(line))
        .map((line) => Number(line.trim().split(/\s+/).at(-1)))
        .filter((pid) => Number.isInteger(pid) && pid > 4);
      return [...new Set(pids)];
    }
  }

  try {
    const out = execFileSync("lsof", ["-ti", `tcp:${port}`], { encoding: "utf8" });
    return [...new Set(out.split(/\s+/).map(Number).filter((pid) => pid > 0))];
  } catch {
    return [];
  }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function freePort() {
  const pids = listeningPids();
  if (pids.length === 0) {
    console.log(`port ${port}: free`);
    return;
  }

  for (const pid of pids) {
    console.log(`port ${port}: stopping pid ${pid}`);
    try {
      if (isWindows) {
        execFileSync("taskkill", ["/PID", String(pid), "/T", "/F"], { stdio: "ignore" });
      } else {
        process.kill(pid, "SIGKILL");
      }
    } catch {
      // The process may have exited between the lookup and the kill.
    }
  }

  for (let attempt = 0; attempt < 20 && listeningPids().length > 0; attempt += 1) {
    await sleep(150);
  }

  if (listeningPids().length > 0) {
    console.error(`port ${port} is still busy; stop the listener and try again`);
    process.exit(1);
  }
}

let child;
let stopping = false;

function stopChild() {
  if (stopping || !child || child.exitCode !== null) {
    return;
  }
  stopping = true;
  try {
    if (isWindows) {
      execFileSync("taskkill", ["/PID", String(child.pid), "/T", "/F"], { stdio: "ignore" });
    } else {
      process.kill(-child.pid, "SIGTERM");
    }
  } catch {
    // Already gone.
  }
}

process.on("SIGINT", () => {
  stopChild();
  process.exit(130);
});
process.on("SIGTERM", () => {
  stopChild();
  process.exit(143);
});

await freePort();

if (target === "api") {
  const apiDir = path.join(repoRoot, "api");
  const uv = isWindows ? "uv.exe" : "uv";
  const reload = process.env.RELOAD === "1" ? ["--reload"] : [];
  // 127.0.0.1 keeps the API off the network; HOST=0.0.0.0 exposes it to a phone.
  const host = process.env.HOST || "127.0.0.1";
  console.log(
    `starting api on http://${host}:${port}${reload.length ? " with reload" : ""}`,
  );
  child = spawn(
    uv,
    ["run", "uvicorn", "app.main:app", ...reload, "--host", host, "--port", String(port)],
    { cwd: apiDir, env: { ...process.env, PORT: String(port) }, stdio: "inherit" },
  );
} else {
  const webDir = path.join(repoRoot, "web");
  const nextBin = path.join(webDir, "node_modules", "next", "dist", "bin", "next");
  if (!existsSync(nextBin)) {
    console.error("web/node_modules/next is missing; run `npm ci` in web/ first");
    process.exit(1);
  }
  console.log(`starting web on http://localhost:${port}`);
  child = spawn(process.execPath, [nextBin, "dev", "--port", String(port)], {
    cwd: webDir,
    env: { ...process.env, PORT: String(port) },
    stdio: "inherit",
    detached: !isWindows,
  });
}

child.on("error", (error) => {
  console.error(error.message);
  process.exit(1);
});

child.on("exit", (code, signal) => {
  if (!stopping) {
    process.exit(code ?? (signal ? 1 : 0));
  }
});
