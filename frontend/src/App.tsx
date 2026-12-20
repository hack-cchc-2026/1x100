import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import { InspectorWorkspace } from "./components/InspectorWorkspace";
import { ManagerWorkspace } from "./components/ManagerWorkspace";
import { AppHeader, RoleGate, type AppRole } from "./components/RoleSelector";
import { planInstanceId, type InspectionPlan } from "./lib/planRooms";
import { compare, compareDistance } from "./lib/tapSpectrum";
import { recordTap, TapRejectedError, type TapCaptureResult, type TapDecision } from "./lib/audioTap";
import {
  selectOfflineStore,
  enqueueOp,
  listOps,
  loadLocalSessions,
  loadPreload,
  saveLocalSession,
  savePreload,
  updateOpState,
  saveTapDraft,
  loadTapDraft,
  clearTapDraft,
} from "./lib/idb";
import { formatEvidenceKind, formatPhotoIssues } from "./lib/labels";
import { processAndCheckPhoto, type ClientPhotoCheck } from "./lib/photoCheck";
import { speakSpanish, stopSpeaking } from "./lib/voice";
import { evaluateStep, measurementBlocker, serializeInputs } from "./lib/normativeCheck";
import type {
  NormativeInputs,
  ControlInstance,
  Observation,
  ProtocolsPayload,
  QueuedOperation,
  ReportVersion,
  SessionSnapshot,
  SiteAssignment,
} from "./types";

import type { Identity } from "./AccessGate";
const ROLE_STORAGE_KEY = "aguila_role_v1";
// Ruta de la demo: los 4 recintos del DEPTO-302 vienen marcados; el inspector solo quita lo que no corresponde.
const DEMO_ROOMS = ["BANO_PRINCIPAL", "COCINA", "TABLERO_ELECTRICO", "DORMITORIO_ESTAR"];
const MAX_PHOTOS_PER_CONTROL = 4;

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
  const [unitId, setUnitId] = useState("DEPTO-302");
  const [inspectorId, setInspectorId] = useState(identity.actor_id ?? "Felipe Riquelme");
  const [selectedRooms, setSelectedRooms] = useState<string[]>(DEMO_ROOMS);

  // Captura paso activo (Inspector)
  const [inspectorText, setInspectorText] = useState("");
  const [reasonText, setReasonText] = useState("");
  const [physicalConfirmed, setPhysicalConfirmed] = useState(false);
  const [tapCapture, setTapCapture] = useState<TapCaptureResult | null>(null);
  const [photoChecks, setPhotoChecks] = useState<ClientPhotoCheck[]>([]);
  const [normativeInputs, setNormativeInputs] = useState<NormativeInputs>({});
  const [recording, setRecording] = useState(false);
  const [recordingSecondsLeft, setRecordingSecondsLeft] = useState<number | null>(null);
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

  const photoSequence = useRef(0);

  function resetCaptureDraft() {
    photoSequence.current++;
    setTapCapture(null);
    setPhotoChecks((prev) => {
      prev.forEach((p) => URL.revokeObjectURL(p.previewUrl));
      return [];
    });
    setInspectorText("");
    setReasonText("");
    setPhysicalConfirmed(false);
    setNormativeInputs({});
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
          : "Listo para terreno sin señal.",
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
      let reviewMessage = "";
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
            if (op.extra_photo_blobs?.length) {
              op.extra_photo_blobs.forEach((blob, idx) => {
                fd.append("extra_photos", blob, `evidence_${idx + 2}.jpg`);
              });
            }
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
            const evaluation = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(evaluation.agent_message || evaluation.detail || `HTTP ${r.status}`);
            if (evaluation.control?.control_state === "INCOMPLETE" && evaluation.agent_message) {
              reviewMessage = evaluation.agent_message;
            } else if (evaluation.control?.control_state === "OBSERVED" && evaluation.visual_assessment) {
              const visual = evaluation.visual_assessment;
              const label = visual.source === "LIVE_VLM" ? "Revisión visual" : "Sin análisis visual";
              reviewMessage ||= `Hallazgo registrado. ${label}: ${visual.summary}`;
            }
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
          kind: reviewMessage ? "warn" : "ok",
          text: reviewMessage || `Sincronización lista: ${synced} registro(s) enviado(s).`,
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
    const acceptablePhotos = photoChecks.filter((p) => p.isAcceptable);
    if (tapCapture) provided.add("AUDIO_TAP");
    if (acceptablePhotos.some(p => !p.reviewPending)) provided.add("PHOTO");
    if (outcome === "CONFORMANT" && (acceptablePhotos.some(p => p.reviewPending) ||
      (!acceptablePhotos.length && Object.keys(ctrl.evidence_urls ?? {}).some(k => k.startsWith("PENDING_PHOTO_"))))) {
      setBanner({kind: "warn", text: "Hay una foto pendiente de revisión. Repite la toma antes de marcar Está bien."});
      return;
    }
    // Tocar "Está bien" es la confirmación humana de la revisión: no hay casilla aparte.
    const attested = physicalConfirmed || outcome === "CONFORMANT";
    if (attested) provided.add("PHYSICAL_CONFIRM");

    if (outcome === "CONFORMANT" && photoChecks.some((p) => !p.isAcceptable)) {
      setBanner({kind: "warn", text: "Una foto salió movida o con poca luz. Repítela antes de marcar Está bien."});
      return;
    }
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

    // Entrecruce normativo: vista previa local; el backend recalcula al sincronizar.
    const normDefs = protocols?.normative_checks?.[ctrl.step_code] ?? [];
    const normativeInputsJson =
      outcome === "NOT_APPLICABLE" || outcome === "DEFERRED"
        ? ""
        : serializeInputs(normDefs, normativeInputs);
    const localNormChecks =
      outcome === "NOT_APPLICABLE"
        ? []
        : outcome === "DEFERRED"
          ? ctrl.normative_checks ?? []
          : evaluateStep(normDefs, normativeInputs);

    const blocker = measurementBlocker(localNormChecks);
    if (outcome === "CONFORMANT" && blocker) {
      setBanner({kind: "warn", text: blocker});
      return;
    }
    // No mostrar conformidad definitiva hasta el recálculo del servidor.
    const awaitingSync = effective === "CONFORMANT";
    if (awaitingSync) {
      effective = "INCOMPLETE";
      msg = "Revisión personal guardada. El control queda pendiente de validación al sincronizar.";
    }
    const updatedControls = session.controls.map((c) =>
      c.instance_id === ctrl.instance_id
        ? {
            ...c,
            normative_checks: localNormChecks,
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
        physical_confirmed: attested,
        ...(normativeInputsJson ? { normative_inputs: normativeInputsJson } : {}),
        ...(tapCapture ? {
          local_comparison: tapCapture.comparison ?? "NO_REFERENCE",
          reference_id: tapCapture.referenceId ?? "",
          ...(tapCapture.decision && tapCapture.comparison !== "NO_REFERENCE"
            ? { tap_decision: tapCapture.decision } : {}),
        } : {}),
      },
      audio_blob: tapCapture?.wavBlob,
      photo_blob: acceptablePhotos[0]?.blob,
      extra_photo_blobs: acceptablePhotos.length > 1 ? acceptablePhotos.slice(1).map((p) => p.blob) : undefined,
      captured_at_local: nowIso,
      sync_state: "PENDING",
    });

    setSession(updatedSnap);
    // El golpe ya quedó en la cola de envío: el borrador local ya no hace falta.
    if (tapCapture) await clearTapDraft(ctrl.instance_id).catch(() => undefined);
    // Permitir continuar recorriendo la obra sin señal aunque lo capturado
    // permanezca pendiente de validación del servidor.
    const nextDraft = awaitingSync ? updatedControls.find((c) =>
      c.instance_id !== ctrl.instance_id && c.control_state === "PENDING"
    ) : undefined;
    setSelectedInstanceId(nextDraft?.instance_id ?? null);
    setOps(await listOps());
    resetCaptureDraft();
    setBanner({
      kind: effective === "INCOMPLETE" ? "warn" : "ok",
      text: msg,
    });
    const nextPrompt = nextDraft ?? rec.next;
    if (nextPrompt) speakSpanish(nextPrompt.voice_prompt);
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
    photoSequence.current++;
    setPhotoChecks((prev) => {
      prev.forEach((p) => URL.revokeObjectURL(p.previewUrl));
      return [];
    });
    setTapCapture(null);
    // Recuperar el golpe grabado y no enviado de este punto (sobrevive a recargar la app).
    const draftInstance = activeCtrl?.instance_id;
    if (draftInstance) {
      void loadTapDraft<TapCaptureResult>(draftInstance).then((draft) => {
        if (draft && currentKey.current === referenceKey) setTapCapture(draft);
      }).catch(() => undefined);
    }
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
    setRecordingSecondsLeft(5);
    // No borrar el golpe anterior: solo se reemplaza si la nueva grabación sirve.
    const ctrlId = activeCtrl.instance_id;
    try {
      const res = await recordTap((sec) => setRecordingSecondsLeft(sec));
      if (currentKey.current !== referenceKey) return;
      if (calibrate) {
        const item = {key: referenceKey, id: makeId("ref"), profile: res.profile, rate: res.rate};
        localStorage.setItem(referenceKey, JSON.stringify(item));
        setReference(item);
        setBanner({kind:"ok", text:"Referencia guardada. Ahora graba el golpe de la cerámica a revisar."});
        return;
      }
      const baseline = reference?.key === referenceKey && reference.rate === res.rate ? reference : null;
      const distance = baseline ? compareDistance(baseline.profile, res.profile) : undefined;
      const comparison = baseline ? compare(baseline.profile, res.profile) : "NO_REFERENCE";
      const message = {
        SIMILAR: "Sonido similar a la referencia. No se detectaron diferencias acústicas significativas.",
        DIFFERENT: "Sonido diferente a la referencia. Esta diferencia por sí sola no permite concluir que la cerámica esté mal instalada. Se recomienda una revisión adicional.",
        NO_REFERENCE: "Resultado no concluyente. Graba una referencia verificada del mismo paño y repite la prueba."
      }[comparison];
      const captured: TapCaptureResult = {...res, comparison, referenceId: baseline?.id, distance, message};
      setTapCapture(captured);
      await saveTapDraft(ctrlId, captured).catch(() => undefined);
      setBanner({kind:comparison === "SIMILAR" ? "info" : "warn", text:message});
    } catch (error) {
      if (error instanceof TapRejectedError) {
        const kept = !calibrate && tapCapture ? " Se mantiene el golpe que ya tenías." : "";
        setBanner({kind:"warn", text: `No se guardó esta grabación. ${error.message}${kept}`});
        return;
      }
      setBanner({kind:"warn", text: error instanceof DOMException
        ? "Revisa el permiso del micrófono y el almacenamiento local."
        : error instanceof Error ? error.message : "Captura interrumpida. Reintenta."});
    } finally {
      setRecording(false);
      setRecordingSecondsLeft(null);
    }
  }

  function handleTapDecision(decision: TapDecision) {
    if (!tapCapture || !activeCtrl || tapCapture.comparison === "NO_REFERENCE") return;
    const next = {...tapCapture, decision: tapCapture.decision === decision ? undefined : decision};
    setTapCapture(next);
    void saveTapDraft(activeCtrl.instance_id, next).catch(() => undefined);
  }

  function handleRemovePhoto(index: number) {
    photoSequence.current++;
    setPhotoChecks((prev) => {
      const target = prev[index];
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((_, i) => i !== index);
    });
  }

  async function handlePhotoPick(e: React.ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(e.target.files ?? []);
    e.target.value = "";
    if (selected.length === 0) return;
    const remaining = MAX_PHOTOS_PER_CONTROL - photoChecks.length;
    if (remaining <= 0) {
      setBanner({
        kind: "warn",
        text: `Máximo ${MAX_PHOTOS_PER_CONTROL} fotos por control. Elimina una para agregar otra.`,
      });
      return;
    }
    const batch = selected.slice(0, remaining);
    const sequence = ++photoSequence.current;
    try {
      const processed: ClientPhotoCheck[] = [];
      const rejected: string[] = [];
      let pendingReview = false;
      for (const file of batch) {
        const check = await processAndCheckPhoto(file);
        let rejection = "";
        if (check.isAcceptable && activeCtrl && session && sequence === photoSequence.current) {
          if (navigator.onLine) {
            setBanner({kind: "info", text: "Revisando la foto para el control actual…"});
            const fd = new FormData();
            fd.append("photo", check.blob, "capture.jpg");
            try {
              const response = await fetch(
                `/api/v1/sessions/${session.session.session_id}/controls/${activeCtrl.instance_id}/photo-review`,
                { method: "POST", body: fd, signal: AbortSignal.timeout(45000) }
              );
              const review = response.ok ? await response.json() : null;
              if (review?.verdict === "UNCERTAIN") {
                check.reviewPending = true;
              } else if (["WRONG_OBJECT", "QUALITY"].includes(review?.verdict)) {
                rejection = review.message;
              } else if (review?.verdict !== "MATCH" && review?.verdict !== "OFF") {
                pendingReview = true;
              }
            } catch {
              pendingReview = true;
            }
          } else {
            pendingReview = true;
          }
        }
        if (sequence !== photoSequence.current) {
          URL.revokeObjectURL(check.previewUrl);
          processed.forEach((p) => URL.revokeObjectURL(p.previewUrl));
          return;
        }
        if (rejection) {
          URL.revokeObjectURL(check.previewUrl);
          rejected.push(rejection);
        } else {
          processed.push(check);
        }
      }
      setPhotoChecks((prev) => [...prev, ...processed].slice(0, MAX_PHOTOS_PER_CONTROL));
      const bad = processed.find((p) => !p.isAcceptable);
      if (rejected.length) {
        setBanner({kind: "warn", text: `${rejected.length} foto(s) sin adjuntar. ${rejected[0]}`});
      } else if (processed.some(p => p.reviewPending)) {
        setBanner({kind: "warn", text: "Foto conservada para revisión. Repite la toma o guarda el control pendiente."});
      } else if (pendingReview && !bad) {
        setBanner({kind: "warn", text: "Foto pendiente de verificación al sincronizar."});
      } else if (bad) {
        setBanner({
          kind: "warn",
          text: `Foto insuficiente: ${formatPhotoIssues(bad.issues)}.`,
        });
      } else {
        const last = processed[processed.length - 1];
        setBanner({
          kind: "ok",
          text: `${processed.length > 1 ? `${processed.length} fotos listas` : "Foto lista"} (${Math.round(last.sizeBytes / 1024)} KB · buena nitidez).`,
        });
      }
    } catch {
      setBanner({
        kind: "danger",
        text: "No se pudo procesar la foto. Intenta tomarla nuevamente.",
      });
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

  async function handleNormativeReview(
    obsId: string,
    decision: "CONFIRMA" | "DESCARTA",
    rationale: string
  ): Promise<boolean> {
    try {
      const r = await fetch(`/api/v1/observations/${obsId}/normative-review`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Actor-Role": "SITE_MANAGER" },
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
          decision === "CONFIRMA"
            ? "Sugerencia normativa confirmada por el Encargado de Obra."
            : "Sugerencia normativa descartada por el Encargado de Obra.",
      });
      loadInbox();
      return true;
    } catch {
      setBanner({
        kind: "danger",
        text: "No se pudo registrar la revisión normativa. Revisa tu conexión e intenta de nuevo.",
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
            photoChecks={photoChecks}
            maxPhotos={MAX_PHOTOS_PER_CONTROL}
            recording={recording}
            recordingSecondsLeft={recordingSecondsLeft}
            normativeInputs={normativeInputs}
            onNormativeInputsChange={setNormativeInputs}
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
            onTapDecision={handleTapDecision}
            onPhotoPick={handlePhotoPick}
            onRemovePhoto={handleRemovePhoto}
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
            onNormativeReview={handleNormativeReview}
          />
        )}
      </main>
    </div>
  );
}
