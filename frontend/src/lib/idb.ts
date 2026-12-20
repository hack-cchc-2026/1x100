import type { ProtocolsPayload, QueuedOperation, SessionSnapshot, SiteAssignment } from "../types";

let DB_NAME = "aguila_offline_v1";

export function selectOfflineStore(scope: string) {
  DB_NAME = scope ? "aguila_offline_v1:" + scope : "aguila_offline_v1";
}
const DB_VERSION = 1;

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains("cache")) db.createObjectStore("cache");
      if (!db.objectStoreNames.contains("sessions")) db.createObjectStore("sessions", { keyPath: "session.session_id" });
      if (!db.objectStoreNames.contains("outbox")) db.createObjectStore("outbox", { keyPath: "op_id" });
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function savePreload(protocols: ProtocolsPayload, assignment: SiteAssignment | null): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("cache", "readwrite");
  tx.objectStore("cache").put(protocols, "protocols");
  tx.objectStore("cache").put(assignment, "site_assignment");
  tx.objectStore("cache").put(new Date().toISOString(), "preloaded_at");
  await new Promise<void>((res, rej) => {
    tx.oncomplete = () => res();
    tx.onerror = () => rej(tx.error);
  });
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
  return { protocols, assignment, preloadedAt };
}

export async function saveLocalSession(snapshot: SessionSnapshot): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("sessions", "readwrite");
  tx.objectStore("sessions").put(snapshot);
  await new Promise<void>((res, rej) => {
    tx.oncomplete = () => res();
    tx.onerror = () => rej(tx.error);
  });
}

export async function loadLocalSessions(): Promise<SessionSnapshot[]> {
  const db = await openDb();
  const tx = db.transaction("sessions", "readonly");
  return new Promise((resolve) => {
    const req = tx.objectStore("sessions").getAll();
    req.onsuccess = () => resolve((req.result as SessionSnapshot[]) ?? []);
    req.onerror = () => resolve([]);
  });
}

export async function enqueueOp(op: QueuedOperation): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("outbox", "readwrite");
  tx.objectStore("outbox").put(op);
  await new Promise<void>((res, rej) => {
    tx.oncomplete = () => res();
    tx.onerror = () => rej(tx.error);
  });
}

export async function listOps(): Promise<QueuedOperation[]> {
  const db = await openDb();
  const tx = db.transaction("outbox", "readonly");
  return new Promise((resolve) => {
    const req = tx.objectStore("outbox").getAll();
    req.onsuccess = () => {
      const all = (req.result as QueuedOperation[]) ?? [];
      all.sort((a, b) => a.captured_at_local.localeCompare(b.captured_at_local));
      resolve(all);
    };
    req.onerror = () => resolve([]);
  });
}

export async function updateOpState(
  op_id: string,
  sync_state: QueuedOperation["sync_state"],
  last_error?: string
): Promise<void> {
  const db = await openDb();
  const tx = db.transaction("outbox", "readwrite");
  const store = tx.objectStore("outbox");
  await new Promise<void>((resolve, reject) => {
    const g = store.get(op_id);
    g.onsuccess = () => {
      const op = g.result as QueuedOperation | undefined;
      if (!op) {
        resolve();
        return;
      }
      op.sync_state = sync_state;
      op.last_error = last_error;
      store.put(op);
      resolve();
    };
    g.onerror = () => reject(g.error);
  });
  await new Promise<void>((res, rej) => {
    tx.oncomplete = () => res();
    tx.onerror = () => rej(tx.error);
  });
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
