import type { ProtocolsPayload, QueuedOperation, SessionSnapshot, SiteAssignment } from "../types";
import { staleControlReviewOpIds } from "./visualGate.ts";

let DB_NAME = "aguila_offline_v1";

export function selectOfflineStore(scope: string) {
  DB_NAME = scope ? "aguila_offline_v1:" + scope : "aguila_offline_v1";
}
const DB_VERSION = 2;

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains("cache")) db.createObjectStore("cache");
      if (!db.objectStoreNames.contains("sessions")) db.createObjectStore("sessions", { keyPath: "session.session_id" });
      if (!db.objectStoreNames.contains("outbox")) db.createObjectStore("outbox", { keyPath: "op_id" });
      const store = req.transaction!.objectStore("outbox");
      const request = store.getAll();
      request.onsuccess = () => {
        const sequences = new Map<string, number>();
        const rows = (request.result as QueuedOperation[]).sort((a, b) =>
          a.captured_at_local.localeCompare(b.captured_at_local) || a.op_id.localeCompare(b.op_id));
        for (const row of rows) {
          row.seq = (sequences.get(row.session_id) ?? 0) + 1;
          sequences.set(row.session_id, row.seq);
          if (String(row.sync_state) === "RECOVERABLE_ERROR") row.sync_state = "RETRY_WAIT";
          if (row.sync_state === "SYNCING") row.sync_state = "PENDING";
          store.put(row);
        }
      };
    };
    req.onsuccess = () => {
      req.result.onversionchange = () => req.result.close();
      resolve(req.result);
    };
    req.onerror = () => reject(req.error);
    req.onblocked = () => reject(new Error("Cierra otras pestañas de Águila para actualizar el almacenamiento."));
  });
}

export async function savePreload(protocols: ProtocolsPayload, assignment: SiteAssignment | null): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("cache", "readwrite");
  const done = transactionDone(tx, db);
  tx.objectStore("cache").put(protocols, "protocols");
  tx.objectStore("cache").put(assignment, "site_assignment");
  tx.objectStore("cache").put(new Date().toISOString(), "preloaded_at");
  await done;
}

export async function loadPreload(): Promise<{
  protocols: ProtocolsPayload | null;
  assignment: SiteAssignment | null;
  preloadedAt: string | null;
}> {
  const db = await openDb();
  const tx = db.transaction("cache", "readonly");
  const store = tx.objectStore("cache");
  const get = <T>(k: string) =>
    new Promise<T | null>((resolve) => {
      const r = store.get(k);
      r.onsuccess = () => resolve((r.result as T) ?? null);
      r.onerror = () => resolve(null);
    });
  const [protocols, assignment, preloadedAt] = await Promise.all([
    get<ProtocolsPayload>("protocols"),
    get<SiteAssignment>("site_assignment"),
    get<string>("preloaded_at"),
  ]);
  db.close();
  return { protocols, assignment, preloadedAt };
}

export async function saveLocalSession(snapshot: SessionSnapshot): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("sessions", "readwrite");
  const done = transactionDone(tx, db);
  tx.objectStore("sessions").put(snapshot);
  await done;
}

export async function loadLocalSessions(): Promise<SessionSnapshot[]> {
  const db = await openDb();
  const tx = db.transaction("sessions", "readonly");
  return new Promise((resolve, reject) => {
    const req = tx.objectStore("sessions").getAll();
    req.onsuccess = () => { db.close(); resolve((req.result as SessionSnapshot[]) ?? []); };
    req.onerror = () => { db.close(); reject(req.error); };
  });
}

function transactionDone(tx: IDBTransaction, db: IDBDatabase): Promise<void> {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => { db.close(); resolve(); };
    tx.onabort = () => { db.close(); reject(tx.error ?? new Error("Transacción local cancelada.")); };
    tx.onerror = () => { db.close(); reject(tx.error ?? new Error("Error de almacenamiento local.")); };
  });
}

export function orderOps(ops: QueuedOperation[]): QueuedOperation[] {
  return [...ops].sort((a, b) => a.session_id.localeCompare(b.session_id) ||
    (a.seq ?? 0) - (b.seq ?? 0) || a.captured_at_local.localeCompare(b.captured_at_local) || a.op_id.localeCompare(b.op_id));
}

export function hasPendingOps(ops: QueuedOperation[], sessionId: string): boolean {
  return ops.some(op => op.session_id === sessionId && op.sync_state !== "CONFIRMED");
}

export function isReviewState(state: QueuedOperation["sync_state"]): boolean {
  return ["AUTH_REQUIRED", "NEEDS_REVIEW", "CONFLICT", "DEAD_LETTER"].includes(state);
}

export function failureState(status: number | undefined, attempts: number, now = Date.now()): Pick<QueuedOperation, "sync_state" | "attempts" | "retry_at"> {
  if (status === 401) return {sync_state: "AUTH_REQUIRED", attempts};
  if (status === 403 || status === 413 || status === 415 || status === 422) return {sync_state: "NEEDS_REVIEW", attempts};
  if (status === 409) return {sync_state: "CONFLICT", attempts};
  // A lost response or rate limit may be retried with the same op_id indefinitely.
  if (status === undefined || status === 429) return {sync_state: "RETRY_WAIT", attempts, retry_at: now + 5000};
  const next = attempts + 1;
  return next >= 3 ? {sync_state: "DEAD_LETTER", attempts: next} :
    {sync_state: "RETRY_WAIT", attempts: next, retry_at: now + 5000 * 2 ** (next - 1)};
}

export async function enqueueOp(op: QueuedOperation, snapshot?: SessionSnapshot): Promise<void> {
  const db = await openDb();
  const tx = db.transaction(["sessions", "outbox"], "readwrite");
  const done = transactionDone(tx, db);
  const store = tx.objectStore("outbox");
  const request = store.getAll();
  request.onsuccess = () => {
    const rows = request.result as QueuedOperation[];
    if (op.kind === "EVALUATE_CONTROL" && op.instance_id) {
      for (const staleId of staleControlReviewOpIds(rows, op.instance_id)) {
        store.delete(staleId);
      }
    }
    const seq = rows.reduce((max, row) => row.session_id === op.session_id ? Math.max(max, row.seq ?? 0) : max, 0) + 1;
    store.add({...op, seq});
    if (snapshot) tx.objectStore("sessions").put(snapshot);
  };
  await done;
}

export async function listOps(): Promise<QueuedOperation[]> {
  const db = await openDb();
  const tx = db.transaction("outbox", "readonly");
  return new Promise((resolve, reject) => {
    const req = tx.objectStore("outbox").getAll();
    req.onsuccess = () => {
      const all = (req.result as QueuedOperation[]) ?? [];
      db.close();
      resolve(orderOps(all));
    };
    req.onerror = () => { db.close(); reject(req.error); };
  });
}

/** Never overwrite a local visit while an unconfirmed operation exists. */
export async function saveSyncedSession(snapshot: SessionSnapshot): Promise<boolean> {
  const db = await openDb();
  const tx = db.transaction(["sessions", "outbox"], "readwrite");
  const done = transactionDone(tx, db);
  let saved = false;
  const request = tx.objectStore("outbox").getAll();
  request.onsuccess = () => {
    if (hasPendingOps(request.result as QueuedOperation[], snapshot.session.session_id)) return;
    tx.objectStore("sessions").put(snapshot);
    saved = true;
  };
  await done;
  return saved;
}

export async function updateOpState(
  op_id: string,
  sync_state: QueuedOperation["sync_state"],
  last_error?: string,
  attempts?: number,
  retry_at?: number
): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("outbox", "readwrite");
  const store = tx.objectStore("outbox");
  const done = transactionDone(tx, db);
  const g = store.get(op_id);
  g.onsuccess = () => {
      const op = g.result as QueuedOperation | undefined;
      if (!op) return;
      op.sync_state = sync_state;
      op.last_error = last_error;
      if (attempts !== undefined) op.attempts = attempts;
      op.retry_at = retry_at;
      store.put(op);
  };
  await done;
}

/** Golpe grabado y aún no enviado: se guarda en el equipo para no perderlo al recargar. */
const tapDraftKey = (instanceId: string) => "tap_draft:" + instanceId;

export async function saveTapDraft<T>(instanceId: string, draft: T): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("cache", "readwrite");
  tx.objectStore("cache").put(draft, tapDraftKey(instanceId));
  await new Promise<void>((res, rej) => {
    tx.oncomplete = () => res();
    tx.onerror = () => rej(tx.error);
  });
}

export async function loadTapDraft<T>(instanceId: string): Promise<T | null> {
  const db = await openDb();
  const tx = db.transaction("cache", "readonly");
  return new Promise((resolve) => {
    const r = tx.objectStore("cache").get(tapDraftKey(instanceId));
    r.onsuccess = () => resolve((r.result as T) ?? null);
    r.onerror = () => resolve(null);
  });
}

export async function clearTapDraft(instanceId: string): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("cache", "readwrite");
  tx.objectStore("cache").delete(tapDraftKey(instanceId));
  await new Promise<void>((res, rej) => {
    tx.oncomplete = () => res();
    tx.onerror = () => rej(tx.error);
  });
}
