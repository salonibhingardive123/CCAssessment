#!/usr/bin/env node
// Session tooling (not part of ActionTrack).
// UserPromptSubmit hook: blocks a new prompt when context usage >= THRESHOLD_PCT.
// Window size defaults to 200000 tokens; override with CONTEXT_WINDOW_TOKENS.
// Fails open (allows the prompt) if usage cannot be determined.
const fs = require("fs");

const THRESHOLD_PCT = Number(process.env.CONTEXT_GUARD_PCT || 50);
const WINDOW = Number(process.env.CONTEXT_WINDOW_TOKENS || 200000);

let raw = "";
process.stdin.on("data", (d) => (raw += d));
process.stdin.on("end", () => {
  try {
    const input = JSON.parse(raw || "{}");
    const lines = fs.readFileSync(input.transcript_path, "utf8").split("\n");
    let used = null;
    for (let i = lines.length - 1; i >= 0; i--) {
      if (!lines[i].trim()) continue;
      let e;
      try { e = JSON.parse(lines[i]); } catch { continue; }
      const u = e && e.message && e.message.usage;
      if (e.isSidechain || !u) continue;
      used = (u.input_tokens || 0) + (u.cache_creation_input_tokens || 0) + (u.cache_read_input_tokens || 0);
      break;
    }
    if (used === null) return;
    const pct = (used / WINDOW) * 100;
    if (pct >= THRESHOLD_PCT) {
      process.stdout.write(JSON.stringify({
        decision: "block",
        reason: `Context is at ~${pct.toFixed(0)}% (${used}/${WINDOW} tokens), at or above the ${THRESHOLD_PCT}% limit. Start a fresh session (or /compact) before sending more prompts.`,
      }));
    }
  } catch {
    /* fail open */
  }
});
