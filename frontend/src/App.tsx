import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import { InspectorWorkspace } from "./components/InspectorWorkspace";
import { ManagerWorkspace } from "./components/ManagerWorkspace";
import { AppHeader, RoleGate, type AppRole } from "./components/RoleSelector";
import { planInstanceId, type InspectionPlan } from "./lib/planRooms";
import { compare } from "./lib/tapSpectrum";
import { recordTap3Seconds, type TapCaptureResult } from "./lib/audioTap";
import {
  selectOfflineStore,
  enqueueOp,
  listOps,
  loadLocalSessions,
  loadPreload,
  saveLocalSession,
  savePreload,
  updateOpState,
} from "./lib/idb";
import { formatEvidenceKind, formatPhotoIssues } from "./lib/labels";
import { processAndCheckPhoto, type ClientPhotoCheck } from "./lib/photoCheck";
import { speakSpanish, stopSpeaking } from "./lib/voice";
import type {
  ControlInstance,
  Observation,
  ProtocolsPayload,
  QueuedOperation,
  ReportVersion,
  SessionSnapshot,
  SiteAssignment,
  VisionHint,
} from "./types";

import type { Identity } from "./AccessGate";
const ROLE_STORAGE_KEY = "aguila_role_v1";

function readSavedRole(): AppRole | null {
  try {
    const val = window.localStorage.getItem(ROLE_STORAGE_KEY);
    return val === "inspector" || val === "manager" ? val : null;
  } catch {
    return null;
  }
}

function makeId(prefix: string): string {
  const rand = Math.random().toString(36).slice(2, 8);
  return `${prefix}_${Date.now().toString(36)}_${rand}`;
}

export default function App({
  identity,
  onLogout,
  onGoLanding,
}: {
  identity: Identity;
  onLogout: () => void;
  onGoLanding?: () => void;
}) {
  const DEFAULT_SITE_ID = identity.site_id;
  const [role, setRole] = useState<AppRole | null>(() => identity.development
    ? readSavedRole()
    : identity.role === "INSPECTOR" ? "inspector" : "manager");
  selectOfflineStore(identity.development ? "" : [identity.site_id,identity.actor_id,role].join(":"));
  const [online, setOnline] = useState<boolean>(navigator.onLine);
  const [protocols, setProtocols] = useState<ProtocolsPayload | null>(null);
  const [assignment, setAssignment] = useState<SiteAssignment | null>(null);
  const [preloadedAt, setPreloadedAt] = useState<string | null>(null);
  const [session, setSession] = useState<SessionSnapshot | null>(null);
  const [ops, setOps] = useState<QueuedOperation[]>([]);
  const [banner, setBanner] = useState<{
    kind: "ok" | "warn" | "danger" | "info";
    text: string;
  } | null>(null);

  // Formulario nueva sesión (Inspector)
  const [unitId, setUnitId] = useState("DEPTO-402");
  const [inspectorId, setInspectorId] = useState(identity.actor_id ?? "Felipe Riquelme");
  const [selectedRooms, setSelectedRooms] = useState<string[]>(["BANO_PRINCIPAL"]);

  // Captura paso activo (Inspector)
  const [inspectorText, setInspectorText] = useState("");
  const [reasonText, setReasonText] = useState("");
  const [physicalConfirmed, setPhysicalConfirmed] = useState(false);
  const [tapCapture, setTapCapture] = useState<TapCaptureResult | null>(null);
  const [photoCheck, setPhotoCheck] = useState<ClientPhotoCheck | null>(null);
  const [visionHint, setVisionHint] = useState<VisionHint | null>(null);
  const [recording, setRecording] = useState(false);
  const [selectedInstanceId, setSelectedInstanceId] = useState<string | null>(null);
  const syncingRef = useRef(false);

  // Bandeja Encargado de Obra e histórico
  const [inboxReports, setInboxReports] = useState<ReportVersion[]>([]);
  const [inboxPendingObs, setInboxPendingObs] = useState<Observation[]>([]);
  const [scorecards, setScorecards] = useState<Array<Record<string, unknown>>>([]);
  const [reviewNote, setReviewNote] = useState<Record<string, string>>({});

  const pendingOpsCount = useMemo(
    () => ops.filter((o) => o.sync_state !== "CONFIRMED").length,
    [ops]
  );

  function resetCaptureDraft() {
    setTapCapture(null);
    setPhotoCheck(null);
    setVisionHint(null);
    setInspectorText("");
    setReasonText("");
    setPhysicalConfirmed(false);
  }

  function handleSelectRole(nextRole: AppRole) {
    setRole(nextRole);
    setBanner(null);
    try {
      window.localStorage.setItem(ROLE_STORAGE_KEY, nextRole);
    } catch {
      // Silencioso si storage no está disponible.
    }
    if (nextRole === "manager" && navigator.onLine) {
      loadInbox();
      loadScorecards();
    }
  }

  function handleClearRole() {
    stopSpeaking();
    setRole(null);
    setBanner(null);
    try {
      window.localStorage.removeItem(ROLE_STORAGE_KEY);
    } catch {
      // Silencioso si storage no está disponible.
    }
  }

  async function refreshLocal() {
    const pre = await loadPreload();
    if (pre.protocols) setProtocols(pre.protocols);
    setAssignment(pre.assignment);
    setPreloadedAt(pre.preloadedAt);
    const localSessions = await loadLocalSessions();
    if (localSessions.length > 0 && !session) {
      localSessions.sort((a, b) =>
        b.session.updated_at.localeCompare(a.session.updated_at)
      );
      setSession(localSessions[0]);
    }
    setOps(await listOps());
  }

  async function prepareOffline() {
    try {
      const [pRes, aRes] = await Promise.all([
        fetch("/api/v1/protocols"),
        fetch(`/api/v1/sites/${DEFAULT_SITE_ID}/assignment`),
      ]);
      if (!pRes.ok) throw new Error("No se pudieron cargar los protocolos.");
      const protoData = (await pRes.json()) as ProtocolsPayload;
      const assignData = await aRes.json();
      const siteAssign: SiteAssignment | null = assignData.assigned
        ? assignData.assignment
        : null;
      await savePreload(protoData, siteAssign);
      setProtocols(protoData);
      setAssignment(siteAssign);
      setPreloadedAt(new Date().toISOString());
      setBanner({
        kind: siteAssign ? "ok" : "warn",
        text: siteAssign
          ? `Listo para terreno sin señal (protocolo v${protoData.protocol_version} · Encargado: ${siteAssign.manager_name}).`
          : "Protocolos guardados en el equipo. Falta asignar Encargado de Obra.",
      });
    } catch {
      setBanner({
        kind: "danger",
        text: "No se pudo conectar para guardar protocolos. Verifica tu señal e intenta de nuevo.",
      });
    }
  }

  async function syncOutbox() {
    if (syncingRef.current) return;
    if (!navigator.onLine) {
      setBanner({
        kind: "warn",
        text: "Sigues sin señal. Todo permanece guardado en este equipo.",
      });
      return;
    }
    syncingRef.current = true;
    try {
      const queue = await listOps();
      let synced = 0;
      const blocked = new Set<string>();
      for (const op of queue) {
        if (op.sync_state === "CONFLICT") blocked.add(op.session_id);
        if (op.sync_state === "CONFIRMED" || blocked.has(op.session_id)) continue;
        await updateOpState(op.op_id, "SYNCING");
        try {
          if (op.kind === "CREATE_SESSION") {
            const r = await fetch("/api/v1/sessions", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(op.payload),
            });
            if (!r.ok) throw new Error(`HTTP ${r.status}`);
            const snap = (await r.json()) as SessionSnapshot;
            await saveLocalSession(snap);
            setSession(snap);
            await updateOpState(op.op_id, "CONFIRMED");
            synced++;
          } else if (op.kind === "EVALUATE_CONTROL" && op.instance_id) {
            const fd = new FormData();
            fd.append("op_id", op.op_id);
            for (const [k, v] of Object.entries(op.payload)) {
              if (typeof v === "string") fd.append(k, v);
              else if (typeof v === "boolean") fd.append(k, v ? "true" : "false");
            }
            if (op.audio_blob) fd.append("audio", op.audio_blob, "tap.wav");
            if (op.photo_blob) fd.append("photo", op.photo_blob, "evidence.jpg");
            const r = await fetch(
              `/api/v1/sessions/${op.session_id}/controls/${op.instance_id}/evaluate`,
              { method: "POST", body: fd }
            );
            if (r.status === 409) {
              blocked.add(op.session_id);
              await updateOpState(
                op.op_id,
                "CONFLICT",
                "Registro duplicado con contenido distinto."
              );
              continue;
            }
            if (!r.ok) throw new Error(`HTTP ${r.status}`);
            const resSnap = await fetch(`/api/v1/sessions/${op.session_id}`);
            if (resSnap.ok) {
              const snap = (await resSnap.json()) as SessionSnapshot;
              await saveLocalSession(snap);
              setSession(snap);
            }
            await updateOpState(op.op_id, "CONFIRMED");
            synced++;
          } else if (op.kind === "CREATE_REPORT") {
            const r = await fetch(`/api/v1/sessions/${op.session_id}/reports`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({...op.payload, op_id: op.op_id}),
            });
            if (r.status === 409) {
              blocked.add(op.session_id);
              await updateOpState(op.op_id, "CONFLICT", "Informe en conflicto.");
              continue;
            }
            if (!r.ok) throw new Error(`HTTP ${r.status}`);
            const resSnap = await fetch(`/api/v1/sessions/${op.session_id}`);
            if (resSnap.ok) {
              const snap = (await resSnap.json()) as SessionSnapshot;
              await saveLocalSession(snap);
              setSession(snap);
            }
            await updateOpState(op.op_id, "CONFIRMED");
            synced++;
          }
        } catch (err) {
          blocked.add(op.session_id);
          await updateOpState(
            op.op_id,
            "RECOVERABLE_ERROR",
            (err as Error).message
          );
        }
      }
      setOps(await listOps());
      if (blocked.size) {
        setBanner({kind:"warn", text:"Hay registros sin sincronizar. Verifica la sesión y reintenta."});
      } else if (synced > 0) {
        setBanner({
          kind: "ok",
          text: `Sincronización lista: ${synced} registro(s) enviado(s).`,
        });
        loadInbox();
      }
    } finally {
      syncingRef.current = false;
    }
  }

  async function loadInbox() {
    if (!identity.development && role !== "manager") return;
    if (!navigator.onLine) return;
    try {
      const r = await fetch(`/api/v1/manager/inbox?site_id=${encodeURIComponent(DEFAULT_SITE_ID)}`);
      if (!r.ok) return;
      const d = await r.json();
      setInboxReports(d.reports ?? []);
      setInboxPendingObs(d.pending_observations ?? []);
    } catch {
      // Silencioso si no hay servidor accesible.
    }
  }

  async function loadScorecards() {
    if (!navigator.onLine) return;
    try {
      const r = await fetch("/api/v1/subcontractors/scorecard");
      if (!r.ok) return;
      const d = await r.json();
      setScorecards(d.scorecards ?? []);
    } catch {
      // Silencioso si está offline.
    }
  }

  useEffect(() => {
    refreshLocal().then(() => {
      if (navigator.onLine) {
        prepareOffline();
        loadInbox();
        loadScorecards();
      }
    });
    const onOnline = () => {
      setOnline(true);
      syncOutbox();
    };
    const onOffline = () => setOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      stopSpeaking();
    };
  }, []);

  async function startSession(plan?: InspectionPlan) {
    if (!protocols) {
      setBanner({
        kind: "danger",
        text: "Conéctate una vez para descargar los protocolos antes de iniciar la visita.",
      });
      return;
    }
    const sid = makeId("ses");
    const nowIso = new Date().toISOString();
    const controls: ControlInstance[] = [];
    const codes = plan ? plan.rooms.map(r => r.room_code) : selectedRooms;
    for (const [index, rcode] of codes.entries()) {
      const label = plan?.rooms[index].label;
      const room = protocols.rooms[rcode];
      if (!room) continue;
      for (const s of [...room.steps].sort((a, b) => a.order - b.order)) {
        controls.push({
          room_label: label,
          instance_id: plan ? planInstanceId(sid, index, s.step_code) : `${sid}__${rcode}__${s.step_code}`,
          session_id: sid,
          room_code: rcode,
          step_code: s.step_code,
          step_order: s.order,
          title: s.title,
          capture_mode: s.capture_mode,
          required_evidence: s.required_evidence,
          specialty: s.specialty,
          severity: s.severity,
          voice_prompt: label ? label + ". " + s.voice_prompt : s.voice_prompt,
          tolerance_ref: s.tolerance_ref,
          remediation_template: s.remediation_template,
          is_applicable: true,
          na_reason: "",
          control_state: "PENDING",
          provided_evidence: [],
          evidence_urls: {},
          deferred_reason: "",
        });
      }
    }
    const snap: SessionSnapshot = {
      session: {
        session_id: sid,
        site_id: DEFAULT_SITE_ID,
        unit_id: unitId.trim().toUpperCase(),
        room_codes: codes,
        plan,
        protocol_version: protocols.protocol_version,
        inspector_id: inspectorId.trim() || "inspector_terreno",
        status: "IN_PROGRESS",
        updated_at: nowIso,
      },
      site_assignment: assignment,
      recipient_warning: assignment ? null : "Falta asignar encargado",
      metrics: {
        applicable_a: controls.length,
        not_applicable_na: 0,
        conformant_c: 0,
        observed_o: 0,
        evaluated_e: 0,
        pending_p: controls.length,
        completeness_pct: controls.length > 0 ? 0 : null,
        completeness_label: controls.length > 0 ? "0,0%" : "Sin base de cálculo",
        compliance_pct: null,
        compliance_label: "Sin base de cálculo",
      },
      next_control: controls[0] ?? null,
      omitted_controls: [],
      controls,
      observations: [],
      reports: [],
    };
    await saveLocalSession(snap);
    await enqueueOp({
      op_id: makeId("op"),
      kind: "CREATE_SESSION",
      session_id: sid,
      payload: {
        session_id: sid,
        site_id: DEFAULT_SITE_ID,
        unit_id: snap.session.unit_id,
        ...(plan ? {plan} : {room_codes: codes}),
        inspector_id: snap.session.inspector_id,
      },
      captured_at_local: nowIso,
      sync_state: "PENDING",
    });
    resetCaptureDraft();
    setSelectedInstanceId(null);
    setSession(snap);
    setOps(await listOps());
    setBanner({
      kind: "ok",
      text: `Visita iniciada con ${controls.length} controles guardados en el equipo.`,
    });
    if (snap.next_control) speakSpanish(snap.next_control.voice_prompt);
    if (navigator.onLine) syncOutbox();
  }

  function recomputeLocal(controls: ControlInstance[]) {
    const na = controls.filter(
      (c) => !c.is_applicable || c.control_state === "NOT_APPLICABLE"
    ).length;
    const app = controls.filter(
      (c) => c.is_applicable && c.control_state !== "NOT_APPLICABLE"
    );
    const a = app.length;
    const c = app.filter((x) => x.control_state === "CONFORMANT").length;
    const o = app.filter((x) => x.control_state === "OBSERVED").length;
    const e = c + o;
    const p = a - e;
    const comp = a > 0 ? Number(((100 * e) / a).toFixed(1)) : null;
    const ok = e > 0 ? Number(((100 * c) / e).toFixed(1)) : null;
    const omitted = app
      .filter(
        (x) =>
          x.control_state === "PENDING" ||
          x.control_state === "INCOMPLETE" ||
          x.control_state === "DEFERRED"
      )
      .map((x) => ({
        instance_id: x.instance_id,
        room_code: x.room_code,
        step_code: x.step_code,
        title: x.title,
        control_state: x.control_state,
        reason:
          x.deferred_reason ||
          (x.control_state === "INCOMPLETE"
            ? "Falta evidencia obligatoria."
            : "Sin ejecutar."),
      }));
    const next =
      app.find((x) => x.control_state === "PENDING") ||
      app.find((x) => x.control_state === "INCOMPLETE") ||
      app.find((x) => x.control_state === "DEFERRED") ||
      null;
    return {
      metrics: {
        applicable_a: a,
        not_applicable_na: na,
        conformant_c: c,
        observed_o: o,
        evaluated_e: e,
        pending_p: p,
        completeness_pct: comp,
        completeness_label:
          comp !== null
            ? `${comp.toFixed(1).replace(".", ",")}%`
            : "Sin base de cálculo",
        compliance_pct: ok,
        compliance_label:
          ok !== null
            ? `${ok.toFixed(1).replace(".", ",")}%`
            : "Sin base de cálculo",
      },
      omitted,
      next,
    };
  }

  const activeCtrl = useMemo(() => {
    if (!session) return null;
    if (selectedInstanceId) {
      const picked = session.controls.find(
        (c) => c.instance_id === selectedInstanceId
      );
      if (picked) return picked;
    }
    return session.next_control ?? null;
  }, [session, selectedInstanceId]);

  async function submitControlAction(
    outcome: "CONFORMANT" | "OBSERVED" | "INCOMPLETE" | "DEFERRED" | "NOT_APPLICABLE"
  ) {
    if (recording || !session || !activeCtrl) return;
    const ctrl = activeCtrl;
    const provided = new Set(ctrl.provided_evidence);
    if (tapCapture) provided.add("AUDIO_TAP");
    if (photoCheck?.isAcceptable) provided.add("PHOTO");
    if (physicalConfirmed) provided.add("PHYSICAL_CONFIRM");

    const missing = ctrl.required_evidence.filter((e) => !provided.has(e));
    let effective = outcome;
    let msg = "Paso guardado en el equipo.";

    if (outcome === "NOT_APPLICABLE" && !reasonText.trim()) {
      setBanner({
        kind: "warn",
        text: "Indica el motivo para marcar el control como no aplicable.",
      });
      return;
    }
    if ((outcome === "CONFORMANT" || outcome === "OBSERVED") && missing.length > 0) {
      effective = "INCOMPLETE";
      const missingLabels = missing.map(formatEvidenceKind).join(", ");
      if (
        ctrl.step_code === "CERAMICA_ADHERENCIA" &&
        provided.has("AUDIO_TAP") &&
        missing.includes("PHOTO")
      ) {
        msg =
          "Ya guardé el audio. Falta la foto del paño. ¿La tomamos ahora o dejamos este punto pendiente?";
      } else {
        msg = `Falta evidencia obligatoria (${missingLabels}). Quedó guardado como pendiente en el equipo.`;
      }
    }

    const updatedControls = session.controls.map((c) =>
      c.instance_id === ctrl.instance_id
        ? {
            ...c,
            is_applicable: outcome !== "NOT_APPLICABLE",
            na_reason:
              outcome === "NOT_APPLICABLE" ? reasonText.trim() : c.na_reason,
            control_state: effective,
            provided_evidence: Array.from(provided),
            deferred_reason:
              outcome === "DEFERRED"
                ? reasonText.trim() || "Postergado por inspector."
                : c.deferred_reason,
          }
        : c
    );
    const rec = recomputeLocal(updatedControls);
    const nowIso = new Date().toISOString();
    const updatedSnap: SessionSnapshot = {
      ...session,
      session: { ...session.session, updated_at: nowIso },
      controls: updatedControls,
      metrics: rec.metrics,
      next_control: rec.next,
      omitted_controls: rec.omitted,
    };

    await saveLocalSession(updatedSnap);
    await enqueueOp({
      op_id: makeId("op"),
      kind: "EVALUATE_CONTROL",
      session_id: session.session.session_id,
      instance_id: ctrl.instance_id,
      payload: {
        // Enviar siempre la intención real del inspector para que el backend cree el hallazgo
        // aun si falta evidencia, manteniendo el control como INCOMPLETE.
        outcome,
        inspector_text: inspectorText,
        reason: reasonText,
        actor_id: session.session.inspector_id,
        captured_at_local: nowIso,
        physical_confirmed: physicalConfirmed,
        ...(tapCapture ? {
          local_comparison: tapCapture.comparison ?? "NO_REFERENCE",
          reference_id: tapCapture.referenceId ?? "",
        } : {}),
      },
      audio_blob: tapCapture?.wavBlob,
      photo_blob: photoCheck?.isAcceptable ? photoCheck.blob : undefined,
      captured_at_local: nowIso,
      sync_state: "PENDING",
    });

    setSession(updatedSnap);
    setSelectedInstanceId(null);
    setOps(await listOps());
    resetCaptureDraft();
    setBanner({
      kind: effective === "INCOMPLETE" ? "warn" : "ok",
      text: msg,
    });
    if (rec.next) speakSpanish(rec.next.voice_prompt);
    if (navigator.onLine) syncOutbox();
  }

  async function requestReport() {
    if (!session) return;
    const nowIso = new Date().toISOString();
    await enqueueOp({
      op_id: makeId("op"),
      kind: "CREATE_REPORT",
      session_id: session.session.session_id,
      payload: { allow_partial: true, actor_id: session.session.inspector_id },
      captured_at_local: nowIso,
      sync_state: "PENDING",
    });
    setOps(await listOps());
    setBanner({
      kind: "ok",
      text: `Informe ${
        session.metrics.pending_p === 0 ? "completo" : "parcial"
      } encolado para el Encargado de Obra.`,
    });
    if (navigator.onLine) syncOutbox();
  }

  type Calibration = {key: string; id: string; profile: number[]; rate: number};
  const referenceKey = JSON.stringify(["tap-v1", identity.site_id, inspectorId, activeCtrl?.instance_id]);
  const [reference, setReference] = useState<Calibration | null>(null);
  const currentKey = useRef(referenceKey);
  useEffect(() => {
    currentKey.current = referenceKey;
    setTapCapture(null);
    try {
      const saved = localStorage.getItem(referenceKey);
      setReference(saved ? JSON.parse(saved) : null);
    } catch {
      setReference(null);
      setBanner({kind:"warn", text:"Referencia local no disponible. Vuelve a calibrar."});
    }
  }, [referenceKey]);

  async function handleTapRecord(calibrate: boolean) {
    if (recording || !activeCtrl) return;
    if (calibrate && !window.confirm("¿La correcta instalación de esta pieza ya fue verificada? Usa el mismo material y soporte que vas a inspeccionar.")) return;
    stopSpeaking();
    setRecording(true);
    setTapCapture(null);
    try {
      const res = await recordTap3Seconds();
      if (currentKey.current !== referenceKey) return;
      if (calibrate) {
        const item = {key: referenceKey, id: makeId("ref"), profile: res.profile, rate: res.rate};
        localStorage.setItem(referenceKey, JSON.stringify(item));
        setReference(item);
        setBanner({kind:"ok", text:"Referencia guardada. Ahora graba la baldosa a inspeccionar."});
        return;
      }
      const baseline = reference?.key === referenceKey && reference.rate === res.rate ? reference : null;
      const comparison = baseline ? compare(baseline.profile, res.profile) : "NO_REFERENCE";
      const message = {
        SIMILAR: "Sonido similar a la referencia. Confirma el resultado de la inspección.",
        DIFFERENT: "Sonido distinto. Repite la medición y revisa la pieza antes de informar.",
        NO_REFERENCE: "Audio capturado sin comparación. Calibra y vuelve a grabar para comparar."
      }[comparison];
      setTapCapture({...res, comparison, referenceId: baseline?.id, message});
      setBanner({kind:comparison === "SIMILAR" ? "info" : "warn", text:message});
    } catch (error) {
      setBanner({kind:"warn", text: error instanceof DOMException
        ? "Revisa el permiso del micrófono y el almacenamiento local."
        : error instanceof Error ? error.message : "Captura interrumpida. Reintenta."});
    } finally {
      setRecording(false);
    }
  }

  async function handlePhotoPick(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const check = await processAndCheckPhoto(file);
      setPhotoCheck(check);
      setVisionHint(null);
      if (check.isAcceptable && online && activeCtrl) {
        void requestVisionHint(check.blob, activeCtrl.room_code, activeCtrl.step_code);
      }
      if (!check.isAcceptable) {
        setBanner({
          kind: "warn",
          text: `Foto insuficiente: ${formatPhotoIssues(check.issues)}.`,
        });
      } else {
        setBanner({
          kind: "ok",
          text: `Foto lista (${Math.round(check.sizeBytes / 1024)} KB · buena nitidez).`,
        });
      }
    } catch {
      setBanner({
        kind: "danger",
        text: "No se pudo procesar la foto. Intenta tomarla nuevamente.",
      });
    } finally {
      e.target.value = "";
    }
  }

  /** Sugerencia opcional del modelo de visión. Si está apagado o falla, no muestra nada. */
  async function requestVisionHint(blob: Blob, roomCode: string, stepCode: string) {
    try {
      const fd = new FormData();
      fd.append("photo", blob, "foto.jpg");
      fd.append("room_code", roomCode);
      fd.append("step_code", stepCode);
      const r = await fetch("/api/v1/vision/suggest", { method: "POST", body: fd });
      if (!r.ok) return;
      const body = (await r.json()) as VisionHint;
      if (body.available && body.element_label) setVisionHint(body);
    } catch {
      /* sin red o sin modelo: el flujo sigue igual */
    }
  }

  async function handleAttachClosurePhoto(
    obsId: string,
    e: React.ChangeEvent<HTMLInputElement>
  ) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const check = await processAndCheckPhoto(file);
      if (!check.isAcceptable) {
        setBanner({
          kind: "warn",
          text: `Foto posterior insuficiente: ${formatPhotoIssues(check.issues)}.`,
        });
        return;
      }
      const fd = new FormData();
      fd.append(
        "closure_note",
        (reviewNote[obsId] ?? "").trim() || "Foto posterior adjuntada."
      );
      fd.append("photo", check.blob, "after.jpg");
      const r = await fetch(`/api/v1/observations/${obsId}/close`, {
        method: "POST",
        body: fd,
      });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setBanner({
        kind: "info",
        text: "Foto posterior guardada. Falta tu validación humana para cerrar el hallazgo.",
      });
      loadInbox();
    } catch {
      setBanner({
        kind: "danger",
        text: "No se pudo subir la foto posterior. Revisa tu conexión e intenta de nuevo.",
      });
    } finally {
      e.target.value = "";
    }
  }

  async function handleTogglePause() {
    if (!session) return;
    const isPaused = session.session.status === "PAUSED";
    const nextStatus = isPaused ? "IN_PROGRESS" : "PAUSED";
    const updatedSnap: SessionSnapshot = {
      ...session,
      session: {
        ...session.session,
        status: nextStatus,
        updated_at: new Date().toISOString(),
      },
    };
    await saveLocalSession(updatedSnap);
    setSession(updatedSnap);
    if (navigator.onLine) {
      try {
        const endpoint = isPaused ? "resume" : "pause";
        const r = await fetch(
          `/api/v1/sessions/${session.session.session_id}/${endpoint}`,
          { method: "POST" }
        );
        if (r.ok) {
          const snap = (await r.json()) as SessionSnapshot;
          await saveLocalSession(snap);
          setSession(snap);
        }
      } catch {
        // Estado preservado localmente en IndexedDB.
      }
    }
    setBanner({
      kind: isPaused ? "ok" : "warn",
      text: isPaused
        ? "Visita retomada desde el último punto guardado."
        : "Visita pausada y guardada en este equipo.",
    });
  }

  async function handleHumanReview(
    obsId: string,
    decision: "APPROVE_CLOSE" | "REOPEN",
    rationale: string
  ): Promise<boolean> {
    try {
      const r = await fetch(`/api/v1/observations/${obsId}/review`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Actor-Role": "SITE_MANAGER",
        },
        body: JSON.stringify({
          decision,
          actor_id: assignment?.manager_name ?? "Encargado Obra",
          actor_role: "SITE_MANAGER",
          rationale,
        }),
      });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setBanner({
        kind: "ok",
        text:
          decision === "APPROVE_CLOSE"
            ? "Hallazgo cerrado y verificado por el Encargado de Obra."
            : "Hallazgo reabierto para nueva corrección en terreno.",
      });
      loadInbox();
      return true;
    } catch {
      setBanner({
        kind: "danger",
        text: "No se pudo registrar la decisión. Revisa tu conexión e intenta de nuevo.",
      });
      return false;
    }
  }

  function handleSelectControl(instanceId: string) {
    if (recording) return;
    resetCaptureDraft();
    setSelectedInstanceId(instanceId);
    const picked = session?.controls.find((c) => c.instance_id === instanceId);
    if (picked) {
      setBanner({ kind: "info", text: `Abriendo paso: ${picked.title}.` });
      speakSpanish(picked.voice_prompt);
    }
  }

  if (role === null) {
    return (
      <RoleGate
        online={online}
        pendingInboxCount={inboxPendingObs.length}
        pendingOpsCount={pendingOpsCount}
        onSelectRole={handleSelectRole}
        onGoLanding={onGoLanding}
      />
    );
  }

  return (
    <div
      className={`app-root ${
        role === "inspector" ? "role-inspector" : "role-manager"
      }`}
    >
      <AppHeader
        role={role}
        online={online}
        pendingOpsCount={pendingOpsCount}
        onChangeRole={identity.development ? handleClearRole : onLogout}
        onSyncQueue={syncOutbox}
      />

      <main className="app-main">
        {banner && (
          <div className={`banner ${banner.kind}`} role="status" aria-live="polite">
            {banner.kind === "ok" ? (
              <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            ) : banner.kind === "info" ? (
              <Info size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            ) : (
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            )}
            <span>{banner.text}</span>
          </div>
        )}

        {role === "inspector" ? (
          <InspectorWorkspace
            online={online}
            protocols={protocols}
            assignment={assignment}
            preloadedAt={preloadedAt}
            pendingOpsCount={pendingOpsCount}
            session={session}
            activeCtrl={activeCtrl}
            unitId={unitId}
            inspectorId={inspectorId}
            selectedRooms={selectedRooms}
            inspectorText={inspectorText}
            reasonText={reasonText}
            physicalConfirmed={physicalConfirmed}
            tapCapture={tapCapture}
            photoCheck={photoCheck}
            visionHint={visionHint}
            recording={recording}
            onUnitIdChange={setUnitId}
            onInspectorIdChange={identity.development ? setInspectorId : () => {}}
            onToggleRoom={(code) =>
              setSelectedRooms((prev) =>
                prev.includes(code)
                  ? prev.filter((x) => x !== code)
                  : [...prev, code]
              )
            }
            onStartSession={startSession}
            onClearSession={() => {
              resetCaptureDraft();
              setSelectedInstanceId(null);
              setSession(null);
            }}
            onTogglePause={handleTogglePause}
            onPrepareOffline={prepareOffline}
            onSyncOutbox={syncOutbox}
            onSpeakPrompt={speakSpanish}
            referenceReady={reference?.key === referenceKey && !!reference}
            onRecordTap={handleTapRecord}
            onPhotoPick={handlePhotoPick}
            onPhysicalConfirmChange={setPhysicalConfirmed}
            onInspectorTextChange={setInspectorText}
            onReasonTextChange={setReasonText}
            onSubmitAction={submitControlAction}
            onSelectControl={handleSelectControl}
            onRequestReport={requestReport}
          />
        ) : (
          <ManagerWorkspace
            online={online}
            protocols={protocols}
            assignment={assignment}
            inboxReports={inboxReports}
            inboxPendingObs={inboxPendingObs}
            scorecards={scorecards}
            reviewNote={reviewNote}
            onReviewNoteChange={(obsId, note) =>
              setReviewNote((prev) => ({ ...prev, [obsId]: note }))
            }
            onRefreshInbox={loadInbox}
            onRefreshScorecards={loadScorecards}
            onAttachClosurePhoto={handleAttachClosurePhoto}
            onHumanReview={handleHumanReview}
          />
        )}
      </main>
    </div>
  );
}
