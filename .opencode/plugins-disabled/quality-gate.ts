/**
 * Quality gate: after any file edit, run scripts/check.sh (lint, types, tests)
 * and, when it fails, feed the failure back to the session as a synthetic
 * message so the agent sees it and continues fixing (PLAN.md lane E).
 *
 * The gate runs through WSL bash because the repo's toolchain (uv, pytest)
 * lives there; check itself is the same script CI runs.
 */

type GateContext = {
  tool: {
    hook(name: "execute.after", callback: (event: ToolAfterEvent) => void | Promise<void>): {
      dispose(): Promise<void>
    }
  }
  session: {
    synthetic(input: { sessionID: string; text: string }): Promise<unknown>
  }
  location?: { directory?: string }
}

type ToolAfterEvent = {
  tool: string
  status: "completed" | "error"
  sessionID?: string
}

const EDITING_TOOLS = new Set(["edit", "write", "multiedit"])
const GATE_TIMEOUT_MS = 10 * 60 * 1000

let inFlight = false
let queued = false

import { execFile } from "node:child_process"

function runCheckScript(): Promise<{ ok: boolean; output: string }> {
  return new Promise((resolve) => {
    execFile(
      "wsl.exe",
      ["bash", "/mnt/c/Users/Danie/Documents/Github/AuthGuard-Interview/scripts/check.sh"],
      { timeout: GATE_TIMEOUT_MS, maxBuffer: 32 * 1024 * 1024 },
      (error, stdout, stderr) => {
        const ok = !error
        const output = `${stdout}\n${stderr}`.trim()
        resolve({ ok, output: ok ? output.slice(-1500) : output.slice(-3000) })
      },
    )
  })
}

export default {
  id: "quality-gate",
  async setup(ctx: GateContext) {
    await ctx.tool.hook("execute.after", (event) => {
      if (!EDITING_TOOLS.has(event.tool) || event.status !== "completed") {
        return
      }
      if (inFlight) {
        queued = true
        return
      }
      inFlight = true
      void (async () => {
        try {
          let result = await runCheckScript()
          while (!ok_gate(result) && queued) {
            queued = false
            result = await runCheckScript()
          }
          queued = false
          if (!ok_gate(result) && event.sessionID) {
            await ctx.session.synthetic({
              sessionID: event.sessionID,
              text:
                "⚠️ QUALITY GATE FAILED — scripts/check.sh is red after your edit. " +
                "Fix it before any further edits.\n\n" +
                result.output,
            })
          }
        } finally {
          inFlight = false
        }
      })()
    })
  },
}

function ok_gate(result: { ok: boolean }): boolean {
  return result.ok
}
