import { randomUUID } from "node:crypto";
import { chmodSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";

/** Separate, write-only public feedback store. Never log submitted content. */
export async function openFeedbackStore() {
  const { DatabaseSync } = await import("node:sqlite");
  const path = resolve(process.env.JOBMCP_FEEDBACK_DB ?? "data/feedback.sqlite");
  mkdirSync(dirname(path), { recursive: true, mode: 0o700 });
  const db = new DatabaseSync(path);
  try {
    chmodSync(path, 0o600);
    db.exec("PRAGMA busy_timeout = 3000");
    return db;
  } catch (error) {
    db.close();
    throw error;
  }
}

export async function saveFeedback(input: { message: string; name?: string; category: string; runId?: string }) {
  const db = await openFeedbackStore();
  try {
    db.exec(`
      CREATE TABLE IF NOT EXISTS feedback (
        id TEXT PRIMARY KEY, created_at TEXT NOT NULL, name TEXT,
        category TEXT NOT NULL, message TEXT NOT NULL, run_id TEXT
      );
      CREATE INDEX IF NOT EXISTS feedback_created_at ON feedback(created_at);`);
    // Bound anonymous writes without collecting IP addresses or user identifiers.
    db.exec("BEGIN IMMEDIATE");
    try {
      if (!db.prepare("PRAGMA table_info(feedback)").all().some(column => column.name === "run_id")) {
        db.exec("ALTER TABLE feedback ADD COLUMN run_id TEXT");
      }
      const recent = db.prepare("SELECT count(*) AS n FROM feedback WHERE created_at >= ?");
      const now = new Date();
      const count = (ms: number) => Number(recent.get(new Date(now.getTime() - ms).toISOString())?.n ?? 0);
      if (count(60_000) >= 30 || count(86_400_000) >= 1000) {
        db.exec("ROLLBACK");
        return null;
      }
      const id = randomUUID();
      const timestamp = now.toISOString();
      db.prepare("INSERT INTO feedback (id, created_at, name, category, message, run_id) VALUES (?, ?, ?, ?, ?, ?)")
        .run(id, timestamp, input.name?.trim() || null, input.category, input.message.trim(), input.runId ?? null);
      db.exec("COMMIT");
      return { id, timestamp };
    } catch (error) {
      db.exec("ROLLBACK");
      throw error;
    }
  } finally {
    db.close();
  }
}
