import { appendFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { randomUUID, timingSafeEqual } from "node:crypto";
import type { IncomingMessage } from "node:http";
let lastWriteSucceeded: boolean | null = null;
export function telemetryHealth() {
  return { durableEnabled: Boolean(process.env.APPLICATION_MCP_TELEMETRY_DIR), lastWriteSucceeded };
}

// This is an operator credential, not a public "exclude me" header.
export function isSynthetic(req: IncomingMessage): boolean {
  const expected = process.env.APPLICATION_MCP_SYNTHETIC_KEY;
  const actual = req.headers["x-jobmcp-synthetic-key"];
  if (!expected || expected.length < 32 || typeof actual !== "string") return false;
  const a = Buffer.from(actual), b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

export function emitTelemetry(kind: "MCP_METRIC" | "MCP_TRAFFIC_V2", event: Record<string, unknown>): void {
  const line = kind + " " + JSON.stringify({
    ...event, eventId: randomUUID(), schemaVersion: 3
  });
  const directory = process.env.APPLICATION_MCP_TELEMETRY_DIR;
  if (directory) {
    try {
      mkdirSync(directory, { recursive: true, mode: 0o700 });
      appendFileSync(join(directory, new Date().toISOString().slice(0, 10) + ".ndjson"),
        line + "\n", { encoding: "utf8", mode: 0o600, flush: true });
      lastWriteSucceeded = true;
    } catch {
      // Do not leak data or silently represent telemetry loss as success.
      console.error("MCP_TELEMETRY_WRITE_FAILED");
      lastWriteSucceeded = false;
    }
  }
  console.log(line);
}
