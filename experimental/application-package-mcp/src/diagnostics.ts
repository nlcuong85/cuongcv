import * as z from "zod/v4";
import { openFeedbackStore } from "./feedback.js";

export const diagnosticId = z.uuidv4();
export const diagnosticEvent = z.strictObject({
  schema_version: z.literal(1),
  event_id: diagnosticId,
  run_id: diagnosticId,
  request_id: diagnosticId.optional(),
  attempt: z.number().int().min(1).max(10),
  stage: z.enum(["download", "verify", "install", "ats", "cv", "cover-letter"]),
  outcome: z.enum(["failed", "blocked", "completed"]),
  code: z.enum(["ok", "timeout", "network", "http_rejected", "mcp_rejected",
    "invalid_response", "checksum_mismatch", "setup_failed", "boot_pending", "local_gate",
    "permission_required", "user_declined", "missing_dependency", "check_busy", "draft_changed"]),
  http_status: z.number().int().min(400).max(599).optional(),
  kit_version: z.string().regex(/^\d{4}\.\d{2}\.\d{2}-workspace\.\d{1,3}$/)
}).refine(value => (value.outcome === "completed") === (value.code === "ok") &&
  (value.http_status !== undefined) === (value.code === "http_rejected"));

export async function saveDiagnostic(event: z.infer<typeof diagnosticEvent>) {
  const db = await openFeedbackStore();
  try {
    db.exec(`CREATE TABLE IF NOT EXISTS diagnostic_events (
      event_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, request_id TEXT,
      attempt INTEGER NOT NULL, stage TEXT NOT NULL, outcome TEXT NOT NULL,
      code TEXT NOT NULL, http_status INTEGER, kit_version TEXT NOT NULL,
      received_at TEXT NOT NULL, UNIQUE (run_id, attempt)
    );
    CREATE INDEX IF NOT EXISTS diagnostic_received_at ON diagnostic_events(received_at);
    CREATE VIEW IF NOT EXISTS diagnostic_run_status AS
      SELECT current.run_id, current.attempt, current.stage, current.code, current.received_at,
        CASE
          WHEN current.outcome = 'completed' AND EXISTS (
            SELECT 1 FROM diagnostic_events AS prior
            WHERE prior.run_id = current.run_id AND prior.attempt < current.attempt AND prior.outcome != 'completed'
          ) THEN 'failed_then_recovered'
          WHEN current.outcome = 'completed' THEN 'completed'
          WHEN current.code = 'user_declined' THEN 'closed_by_user'
          ELSE 'no_completion_recorded'
        END AS status
      FROM diagnostic_events AS current
      WHERE NOT EXISTS (SELECT 1 FROM diagnostic_events AS later
        WHERE later.run_id = current.run_id AND later.attempt > current.attempt);`);
    const now = new Date();
    db.exec("BEGIN IMMEDIATE");
    try {
      db.prepare("DELETE FROM diagnostic_events WHERE received_at < ?")
        .run(new Date(now.getTime() - 30 * 86400_000).toISOString());
      const already = db.prepare("SELECT * FROM diagnostic_events WHERE event_id = ? OR (run_id = ? AND attempt = ?)")
        .get(event.event_id, event.run_id, event.attempt);
      if (already) {
        db.exec("COMMIT");
        const replay = Object.entries(event).every(([key, value]) => key === "schema_version" || already[key] === value)
          && (already.request_id ?? undefined) === event.request_id && (already.http_status ?? undefined) === event.http_status;
        return replay ? "recorded" : "conflict";
      }
      const count = db.prepare("SELECT count(*) AS n FROM diagnostic_events WHERE received_at >= ?");
      if (Number(count.get(new Date(now.getTime() - 60_000).toISOString())?.n) >= 60 ||
          Number(count.get(new Date(now.getTime() - 86400_000).toISOString())?.n) >= 2000) {
        db.exec("COMMIT");
        return "capacity";
      }
      db.prepare(`INSERT INTO diagnostic_events
        (event_id, run_id, request_id, attempt, stage, outcome, code, http_status, kit_version, received_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`).run(event.event_id, event.run_id, event.request_id ?? null,
        event.attempt, event.stage, event.outcome, event.code, event.http_status ?? null, event.kit_version, now.toISOString());
      db.exec("COMMIT");
      return "recorded";
    } catch (error) {
      db.exec("ROLLBACK");
      throw error;
    }
  } finally {
    db.close();
  }
}
