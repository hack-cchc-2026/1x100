import { nextUnvisited } from "../lib/visit";
import { PlanImport } from "./PlanImport";
import { VisualGuideCard } from "./VisualGuideCard";
import { getVisualGuideForItem } from "../constants/visualGuides";
import { TrackerStrip } from "./DesignPrimitives";
import { buildSessionTracker } from "../lib/analyticsLayout";
import { evaluateStep, measurementBlocker } from "../lib/normativeCheck";
import { BEDROOM_STEP, bedroomGuideElements, VISIBLE_ELEMENT_LABELS } from "../lib/bedroomVisualGuide";
import { NormativeCheckPanel } from "./NormativeCheckPanel";
import type { InspectionPlan } from "../lib/planRooms";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Circle,
  Clock,
  ClipboardList,
  Cpu,
  Eye,
  FileCheck2,
  FileText,
  Keyboard,
  LayoutGrid,
  Loader2,
  Mic,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  Volume2,
  WifiOff,
  Wrench,
  XCircle,
} from "lucide-react";
import { TAP_DISTANCE_HINT, type TapCaptureResult, type TapDecision } from "../lib/audioTap";
import {
  formatControlState,
  formatEvidenceKind,
  formatPhotoIssues,
  formatRoomName,
  formatSeverity,
  getTaskCategory,
} from "../lib/labels";
import type { ClientPhotoCheck } from "../lib/photoCheck";
import type {
  ControlInstance,
  NormativeInputs,
  ProtocolsPayload,
  SessionSnapshot,
  SiteAssignment,
  VisualAlignmentResult,
} from "../types";
import { formatVisualRejectionAlert } from "../lib/visualGate";

type InspectorSubTab = "recorrido" | "resumen";

interface AgentTraceStep {
  step: string;
  detail: string;
  status: "ok" | "warn" | "info";
  duration_ms?: number | null;
}

const THINKING_STAGES = [
  "1. Leyendo contexto del paso y evidencia",
  "2. Cruzando 114 reglas normativas",
  "3. Evaluando respuesta y guardrails",
];

const SECONDARY_REASON_CHIPS = [
  "Sin agua en red",
  "Recinto cerrado",
  "Falta terminación",
  "Sin energía eléctrica",
];

interface InspectorWorkspaceProps {
  online: boolean;
  protocols: ProtocolsPayload | null;
  assignment: SiteAssignment | null;
  preloadedAt: string | null;
  pendingOpsCount: number;
  session: SessionSnapshot | null;
  activeCtrl: ControlInstance | null;
  unitId: string;
  inspectorId: string;
  selectedRooms: string[];
  inspectorText: string;
  reasonText: string;
  physicalConfirmed: boolean;
  tapCapture: TapCaptureResult | null;
  photoChecks: ClientPhotoCheck[];
  visualRejection?: VisualAlignmentResult | null;
  maxPhotos: number;
  recording: boolean;
  recordingSecondsLeft: number | null;
  normativeInputs: NormativeInputs;
  onNormativeInputsChange: (next: NormativeInputs) => void;
  onUnitIdChange: (v: string) => void;
  onInspectorIdChange: (v: string) => void;
  onToggleRoom: (roomCode: string) => void;
  onStartSession: (plan?: InspectionPlan) => Promise<void>;
  onClearSession: () => void;
  onTogglePause: () => void;
  onPrepareOffline: () => void;
  onSyncOutbox: () => void;
  onSpeakPrompt: (text: string) => void;
  onRecordTap: (reference: boolean) => void;
  onTapDecision: (decision: TapDecision) => void;
  referenceReady: boolean;
  onPhotoPick: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onRemovePhoto: (index: number) => void;
  onPhysicalConfirmChange: (checked: boolean) => void;
  onInspectorTextChange: (v: string) => void;
  onReasonTextChange: (v: string) => void;
  onSubmitAction: (
    outcome: "CONFORMANT" | "OBSERVED" | "INCOMPLETE" | "DEFERRED" | "NOT_APPLICABLE"
  ) => void;
  onSelectControl: (instanceId: string) => void;
  onRequestReport: () => void;
}

/**
 * Espacio exclusivo del Inspector en terreno: recorrido guiado paso a paso,
 * captura de evidencia con una mano, resumen de avance y envío de informe.
 */
export function InspectorWorkspace({
  online,
  protocols,
  assignment,
  preloadedAt,
  pendingOpsCount,
  session,
  activeCtrl,
  unitId,
  inspectorId,
  selectedRooms,
  inspectorText,
  reasonText,
  physicalConfirmed,
  tapCapture,
  photoChecks,
  visualRejection = null,
  maxPhotos,
  recording,
  recordingSecondsLeft,
  normativeInputs,
  onNormativeInputsChange,
  onUnitIdChange,
  onInspectorIdChange,
  onToggleRoom,
  onStartSession,
  onClearSession,
  onTogglePause,
  onPrepareOffline,
  onSyncOutbox,
  onSpeakPrompt,
  onRecordTap,
  onTapDecision,
  referenceReady,
  onPhotoPick,
  onRemovePhoto,
  onPhysicalConfirmChange,
  onInspectorTextChange,
  onReasonTextChange,
  onSubmitAction,
  onSelectControl,
  onRequestReport,
}: InspectorWorkspaceProps) {
  const [requestedTab, setSubTab] = useState<InspectorSubTab>("recorrido");
  const endOfWalk = !!session && !activeCtrl;
  const subTab = endOfWalk ? "resumen" : requestedTab;
  useEffect(() => {
    if (endOfWalk) window.scrollTo(0, 0);
  }, [endOfWalk]);
  const [showNoteInput, setShowNoteInput] = useState(false);
  const [secondaryAction, setSecondaryAction] = useState<"DEFERRED" | "NOT_APPLICABLE" | null>(null);
  const [fromPlan, setFromPlan] = useState(false);
  const [showOfflineTools, setShowOfflineTools] = useState(false);
  const [listening, setListening] = useState(false);
  const [copilotReply, setCopilotReply] = useState<string | null>(null);
  const [pendingVoiceOutcome, setPendingVoiceOutcome] = useState<
    "CONFORMANT" | "OBSERVED" | null
  >(null);
  const [askText, setAskText] = useState("");
  const [showAskInput, setShowAskInput] = useState(false);
  const [asking, setAsking] = useState(false);
  const [copilotCitations, setCopilotCitations] = useState<
    Array<{ rule_id: string; source: string; article: string; snippet: string; is_draft: boolean }>
  >([]);
  const [copilotSafetyNotice, setCopilotSafetyNotice] = useState<string | null>(null);
  const [copilotNormNotice, setCopilotNormNotice] = useState<string | null>(null);
  const [copilotResume, setCopilotResume] = useState<string | null>(null);
  const [attachPhoto, setAttachPhoto] = useState(false);
  const [imageModel, setImageModel] = useState<string | null>(null);
  const [copilotEngine, setCopilotEngine] = useState<string | null>(null);
  const [copilotTrace, setCopilotTrace] = useState<AgentTraceStep[]>([]);
  const [copilotLatencyMs, setCopilotLatencyMs] = useState<number | null>(null);
  const [thinkingStage, setThinkingStage] = useState(0);
  const [serverStt, setServerStt] = useState(false);
  const mediaRecRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const mediaTimerRef = useRef<number | null>(null);
  const agentAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!online) {
      setServerStt(false);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    void fetch("/api/v1/agent/status", {signal: controller.signal})
      .then(async res => res.ok ? await res.json() : null)
      .then(status => {
        if (!controller.signal.aborted) setServerStt(status?.stt_configured === true);
      })
      .catch(() => { if (!controller.signal.aborted) setServerStt(false); })
      .finally(() => window.clearTimeout(timer));
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [online]);

  useEffect(() => {
    if (!asking) {
      setThinkingStage(0);
      return;
    }
    setThinkingStage(0);
    const id = window.setInterval(() => {
      setThinkingStage((prev) => (prev < THINKING_STAGES.length - 1 ? prev + 1 : prev));
    }, 550);
    return () => window.clearInterval(id);
  }, [asking]);

  useEffect(() => {
    return () => {
      if (mediaTimerRef.current !== null) {
        window.clearTimeout(mediaTimerRef.current);
        mediaTimerRef.current = null;
      }
      if (mediaRecRef.current && mediaRecRef.current.state !== "inactive") {
        mediaRecRef.current.onstop = null;
        mediaRecRef.current.stop();
      }
      mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
      mediaRecRef.current = null;
      agentAbortRef.current?.abort();
      agentAbortRef.current = null;
    };
  }, []);

  const progressPct = session
    ? session.metrics.applicable_a > 0
      ? Math.round((session.metrics.evaluated_e / session.metrics.applicable_a) * 100)
      : 0
    : 0;

  const sessionTrackerItems = useMemo(
    () =>
      session
        ? buildSessionTracker(session.controls, activeCtrl?.instance_id)
        : [],
    [session, activeCtrl?.instance_id]
  );

  const currentStepNumber = session && activeCtrl
    ? session.controls.findIndex(c => c.instance_id === activeCtrl.instance_id) + 1
    : 0;

  function appendQuickChip(chip: string) {
    const trimmed = inspectorText.trim();
    if (trimmed.toLowerCase().includes(chip.toLowerCase())) return;
    onInspectorTextChange(trimmed ? `${trimmed}. ${chip}` : chip);
  }

  const acceptablePhotos = useMemo(
    () => photoChecks.filter((p) => p.isAcceptable),
    [photoChecks]
  );

  // A retake or a different control invalidates both delayed voice callbacks and replies.
  const turnVersion = useMemo(() => Symbol(), [
    session?.session.session_id, activeCtrl?.instance_id, photoChecks,
  ]);
  const captureVersion = useRef<symbol | null>(turnVersion);
  useEffect(() => {
    captureVersion.current = turnVersion;
    setAttachPhoto(false);
    setAsking(false);
    clearCopilotTurn();
    return () => {
      captureVersion.current = null;
      agentAbortRef.current?.abort();
    };
  }, [turnVersion]);

  function clearCopilotTurn() {
    setImageModel(null);
    setPendingVoiceOutcome(null);
    setCopilotReply(null);
    setCopilotCitations([]);
    setCopilotSafetyNotice(null);
    setCopilotNormNotice(null);
    setCopilotResume(null);
    setCopilotEngine(null);
    setCopilotTrace([]);
    setCopilotLatencyMs(null);
    setShowAskInput(false);
  }

  function handleActionAndReset(
    outcome: "CONFORMANT" | "OBSERVED" | "INCOMPLETE" | "DEFERRED" | "NOT_APPLICABLE"
  ) {
    onSubmitAction(outcome);
    setSecondaryAction(null);
    setShowNoteInput(false);
    clearCopilotTurn();
  }

  function voiceGuard(transcript: string, reply = "", ruleIds: string[] = []): string | null {
    const normalize = (value: string) => value.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
    const spoken = normalize(`${transcript} ${reply}`);
    const safe: string[] = [];
    if (ruleIds.includes("RIDAA-R03") || /\b(ridaa[- ]r03|presuriz\w*|prueba\s+(?:de\s+)?presion|aument\w*\s+la\s+presion)\b/.test(spoken)) {
      safe.push("No presurices ni intervengas instalaciones. Solicita revisión profesional autorizada.");
    }
    if (ruleIds.some(id => id === "RIC-E04" || id === "RIC-E07") || /\b(ric[- ]e0[47]|(?:abr\w*|destap\w*|desmont\w*|retir\w*)\b[^.!?]{0,70}\b(?:tablero|caja)s?\b|(?:toc\w*|manipul\w*)\b[^.!?]{0,50}\b(?:conductor|cable)(?:es|s)?)\b/.test(spoken)) {
      safe.push("No abras tableros ni cajas energizadas ni manipules conductores. Solicita revisión profesional autorizada.");
    }
    if (/\b(cierra|cerrar|cierre|cerralo|cerrarla|cerrad[oa]|resuelt[oa]|se cerro)\b/.test(spoken) &&
        /\b(hallazgo|observacion|falla|defecto|incidencia)s?\b|\b(se puede cerrar|puedo cerrar|cerralo|cerrarla)\b/.test(spoken)) {
      safe.push("El cierre requiere revisión y decisión humana del Encargado de Obra.");
    }
    if (safe.length) return safe.join(" ");
    if (/\b(no\s+(?:esta\s+|es\s+)?conforme|no\s+se\s+ve|no\s+(?:estoy\s+segur[oa]|se|creo)|tal\s+vez|quizas|dudo|parece\s+que)\b|\b(no\s+hay|no\s+tiene|sin|ningun[ao]?|cero)\s+(?:un[ao]?\s+)?(hallazgo|observacion|defecto|falla)s?\b/.test(normalize(transcript))) {
      return "Revisa el control y confirma manualmente el resultado con los botones.";
    }
    return null;
  }

  function applyAgentResponse(data: {
    transcript: string;
    speech_reply: string;
    action: string;
    args?: Record<string, string>;
    citations?: Array<{ rule_id: string; source: string; article: string; snippet: string; is_draft: boolean }>;
    requires_confirmation?: boolean;
    resume_prompt?: string | null;
    engine?: string;
    image_model?: string | null;
    safety_notice?: string | null;
    aviso_normativo?: string | null;
    reasoning_steps?: AgentTraceStep[];
    latency_ms?: number | null;
  }) {
    const guarded = voiceGuard(data.transcript, `${data.speech_reply} ${data.args?.note ?? ""}`, data.citations?.map(c => c.rule_id));
    setPendingVoiceOutcome(null);
    setCopilotReply(guarded ?? data.speech_reply);
    setCopilotCitations(data.citations ?? []);
    setCopilotSafetyNotice(data.safety_notice ?? null);
    setCopilotNormNotice(data.aviso_normativo ?? null);
    setCopilotResume(data.resume_prompt ?? null);
    setCopilotEngine(data.engine ?? null);
    setImageModel(data.image_model ?? null);
    setCopilotTrace(Array.isArray(data.reasoning_steps) ? data.reasoning_steps : []);
    setCopilotLatencyMs(typeof data.latency_ms === "number" ? data.latency_ms : null);
    onSpeakPrompt(guarded ?? data.speech_reply);
    if (guarded) return;

    if (data.args?.note) {
      appendQuickChip(data.args.note);
    }
    if (data.action === "REPEAT_STEP" && activeCtrl) {
      onSpeakPrompt(activeCtrl.voice_prompt);
    } else if (data.action === "TRIGGER_PHOTO") {
      document.getElementById("inp-step-photo")?.focus();
    } else if (
      data.action === "TRIGGER_TAP_TEST" &&
      activeCtrl?.required_evidence.includes("AUDIO_TAP")
    ) {
      onRecordTap(false);
    } else if (data.action === "OPEN_FINDING") {
      setPendingVoiceOutcome("OBSERVED");
    } else if (data.action === "MARK_CONFORMANT") {
      setPendingVoiceOutcome("CONFORMANT");
    } else if (data.action === "NEXT_CONTROL" && session) {
      const next = nextUnvisited(session.controls, activeCtrl?.instance_id);
      if (next) onSelectControl(next.instance_id);
      else setSubTab("resumen");
    }
  }

  async function sendAgentTurn({
    text,
    audioBlob,
    withPhoto = attachPhoto,
  }: {
    text?: string;
    audioBlob?: Blob;
    withPhoto?: boolean;
  }): Promise<boolean> {
    if (turnVersion !== captureVersion.current) return true;
    if (!session || !activeCtrl || !online) return false;
    const captures = withPhoto ? acceptablePhotos : [];
    const hasCapture = captures.length > 0;
    setImageModel(null);
    setCopilotEngine(null);
    setCopilotReply(null);
    setAsking(true);
    setPendingVoiceOutcome(null);
    setCopilotTrace([]);
    setCopilotLatencyMs(null);
    agentAbortRef.current?.abort();
    const controller = new AbortController();
    agentAbortRef.current = controller;
    const timeoutId = window.setTimeout(
      () => controller.abort(),
      captures.length > 1 ? 35000 * captures.length + 20000 : hasCapture ? 52000 : 39000
    );
    try {
      const fd = new FormData();
      fd.append("session_id", session.session.session_id);
      fd.append("instance_id", activeCtrl.instance_id);
      fd.append(
        "photo_status",
        photoChecks.length === 0
          ? "MISSING"
          : acceptablePhotos.length > 0
            ? "OK"
            : "REJECTED"
      );
      fd.append("tap_comparison", tapCapture?.comparison ?? "NONE");
      if (tapCapture) {
        const parts = [`comparacion=${tapCapture.comparison ?? "NO_REFERENCE"}`];
        if (typeof tapCapture.distance === "number") {
          parts.push(`distancia=${tapCapture.distance.toFixed(2)}`);
        }
        if (typeof tapCapture.lowBandRatio === "number") {
          parts.push(`baja_frec=${Math.round(tapCapture.lowBandRatio * 100)}%`);
        }
        if (typeof tapCapture.centroidHz === "number") {
          parts.push(`centroide=${Math.round(tapCapture.centroidHz)}Hz`);
        }
        fd.append("tap_summary", parts.join("; "));
      }
      if (text) fd.append("transcript_text", text);
      captures.forEach((p, idx) => {
        fd.append("photos", p.blob, `control-${idx + 1}.jpg`);
      });
      if (audioBlob) {
        const extension = /mp4|m4a/.test(audioBlob.type) ? "mp4" : /ogg/.test(audioBlob.type) ? "ogg" : "webm";
        fd.append("audio", audioBlob, `voice.${extension}`);
      }

      const res = await fetch("/api/v1/agent/turn", {
        method: "POST",
        body: fd,
        signal: controller.signal,
      });
      if (!res.ok) {
        const error = await res.json().catch(() => null);
        throw new Error(typeof error?.detail === "string" ? error.detail : "");
      }
      const data = await res.json();
      if (controller.signal.aborted || controller !== agentAbortRef.current) return true;
      if (audioBlob && !data.transcript) {
        setServerStt(false);
        return false;
      }
      if (hasCapture && !data.image_model) {
        setCopilotReply("Sin análisis visual. Reintenta o continúa con la inspección manual.");
        return true;
      }
      applyAgentResponse(data);
      return true;
    } catch (error) {
      if (controller !== agentAbortRef.current || turnVersion !== captureVersion.current) return true;
      if (hasCapture) {
        setCopilotReply(error instanceof Error && error.message && !controller.signal.aborted
          ? "Sin análisis visual. " + error.message
          : "Sin respuesta visual. Reintenta o revisa la foto manualmente.");
        return true;
      }
      return false;
    } finally {
      window.clearTimeout(timeoutId);
      if (agentAbortRef.current === controller) {
        agentAbortRef.current = null;
        setAsking(false);
      }
    }
  }

  function runLocalVoiceRouter(transcript: string) {
    setImageModel(null);
    if (!activeCtrl) return;
    setPendingVoiceOutcome(null);
    const setOfflineTrace = (detail: string, status: "ok" | "warn" | "info" = "ok") => {
      setCopilotEngine("LOCAL_OFFLINE");
      setCopilotLatencyMs(1);
      setCopilotTrace([
        { step: "Router de voz offline", detail: transcript ? `Texto: "${transcript.slice(0, 90)}"` : "Sin voz detectada.", status: transcript ? "info" : "warn" },
        { step: "Validación local de paso", detail, status },
      ]);
    };
    const lower = transcript.toLowerCase();
    if (!transcript) {
      setCopilotReply("No alcancé a escuchar bien. Intenta nuevamente.");
      setOfflineTrace("Sin coincidencia; se solicitó repetir.", "warn");
      return;
    }
    const guarded = voiceGuard(transcript);
    if (guarded) {
      setCopilotReply(guarded);
      onSpeakPrompt(guarded);
      return;
    }
    if (lower.includes("repite") || lower.includes("escuchar")) {
      onSpeakPrompt(activeCtrl.voice_prompt);
      setCopilotReply(`Repetido: "${activeCtrl.voice_prompt}"`);
      setOfflineTrace("Instrucción del paso repetida por voz.");
      return;
    }
    if (lower.includes("foto") || lower.includes("cámara") || lower.includes("camara")) {
      document.getElementById("inp-step-photo")?.focus();
      setCopilotReply(`Escuché "${transcript}". Toca "Tomar foto del paño" para capturar la evidencia.`);
      setOfflineTrace("Foco movido a captura fotográfica.");
      return;
    }
    if (
      (lower.includes("golpe") || lower.includes("audio")) &&
      activeCtrl.required_evidence.includes("AUDIO_TAP")
    ) {
      setCopilotReply(`Escuché "${transcript}". Iniciando prueba de golpe de 5 segundos.`);
      setOfflineTrace("Prueba acústica disparada localmente.");
      onRecordTap(false);
      return;
    }
    if (
      lower.includes("hallazgo") ||
      lower.includes("soplad") ||
      lower.includes("huec") ||
      lower.includes("falla")
    ) {
      appendQuickChip(transcript);
      setPendingVoiceOutcome("OBSERVED");
      setCopilotReply(`Escuché "${transcript}". ¿Confirmo registrar un hallazgo con esa nota?`);
      setOfflineTrace("Acción OBSERVED en espera de confirmación humana.", "info");
      return;
    }
    if (lower.includes("conforme") || lower.includes("listo") || lower === "ok") {
      setPendingVoiceOutcome("CONFORMANT");
      setCopilotReply(`Escuché "${transcript}". ¿Confirmo marcar este paso como Conforme?`);
      setOfflineTrace("Acción CONFORMANT en espera de confirmación humana.", "info");
      return;
    }
    appendQuickChip(transcript);
    setCopilotReply(`Nota agregada por voz: "${transcript}".`);
    setOfflineTrace("Nota agregada sin modificar estado del control.");
  }

  function startSpeechRecognitionFallback() {
    if (!activeCtrl) return;
    type SpeechRecInstance = {
      lang: string;
      continuous: boolean;
      interimResults: boolean;
      onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
      onerror: (() => void) | null;
      onend: (() => void) | null;
      start: () => void;
    };
    type SpeechRecCtor = new () => SpeechRecInstance;
    const win = window as unknown as {
      SpeechRecognition?: SpeechRecCtor;
      webkitSpeechRecognition?: SpeechRecCtor;
    };
    const Ctor = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!Ctor) {
      setCopilotReply(
        "Modo voz offline no disponible en este navegador. Usa los botones de consulta rápida o notas."
      );
      return;
    }
    try {
      const rec = new Ctor();
      rec.lang = "es-CL";
      rec.continuous = false;
      rec.interimResults = false;
      setListening(true);
      setCopilotReply("Escuchando… habla breve junto al micrófono.");
      rec.onresult = (ev) => {
        const transcript = (ev.results?.[0]?.[0]?.transcript ?? "").trim();
        if (online) {
          void sendAgentTurn({ text: transcript }).then((ok) => {
            if (!ok) runLocalVoiceRouter(transcript);
          });
        } else {
          runLocalVoiceRouter(transcript);
        }
      };
      rec.onerror = () => {
        setCopilotReply(
          "No se pudo transcribir el audio ahora. Revisa permisos o usa los botones rápidos."
        );
      };
      rec.onend = () => setListening(false);
      rec.start();
    } catch {
      setListening(false);
      setCopilotReply(
        "No se pudo activar el micrófono. Usa los botones de consulta rápida o notas."
      );
    }
  }

  function stopMediaRecording() {
    if (mediaTimerRef.current !== null) {
      window.clearTimeout(mediaTimerRef.current);
      mediaTimerRef.current = null;
    }
    if (mediaRecRef.current && mediaRecRef.current.state !== "inactive") {
      mediaRecRef.current.stop();
    }
  }

  async function handlePushToTalk() {
    if (!activeCtrl) return;
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    // Segundo toque detiene grabación y envía al backend.
    if (listening && mediaRecRef.current) {
      stopMediaRecording();
      return;
    }

    setPendingVoiceOutcome(null);
    setCopilotSafetyNotice(null);
    setCopilotNormNotice(null);

    if (
      online && serverStt &&
      typeof MediaRecorder !== "undefined" &&
      navigator.mediaDevices?.getUserMedia
    ) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaStreamRef.current = stream;
        const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : undefined;
        const recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
        const chunks: BlobPart[] = [];
        mediaRecRef.current = recorder;
        setListening(true);
        setCopilotReply("Grabando… toca otra vez para enviar (máx. 8 s).");

        recorder.ondataavailable = (ev) => {
          if (ev.data.size > 0) chunks.push(ev.data);
        };
        recorder.onstop = () => {
          mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
          mediaStreamRef.current = null;
          mediaRecRef.current = null;
          setListening(false);
          const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
          if (blob.size < 256) {
            setCopilotReply("Audio muy corto. Intenta hablar un segundo más.");
            return;
          }
          void sendAgentTurn({ audioBlob: blob }).then((ok) => {
            if (!ok) {
              setCopilotReply(
                "Transcripción remota no disponible. Toca 'Hablar' para usar el reconocimiento del navegador o usa las consultas rápidas."
              );
            }
          });
        };
        recorder.start();
        mediaTimerRef.current = window.setTimeout(stopMediaRecording, 8000);
        return;
      } catch {
        setListening(false);
      }
    }

    startSpeechRecognitionFallback();
  }

  async function handleQuickNormQuery(query: string, withPhoto = attachPhoto) {
    if (!activeCtrl) return;
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    const ok = await sendAgentTurn({ text: query, withPhoto });
    if (!ok) {
      setCopilotReply(
        "Sin conexión para consultar el catálogo normativo ahora. Sigue la referencia CDT visible en la tarjeta."
      );
    }
  }

  function renderCategoryIcon(category: "acoustic" | "physical" | "visual") {
    if (category === "acoustic") return <Mic size={15} />;
    if (category === "physical") return <Wrench size={15} />;
    return <Eye size={15} />;
  }

  function renderStateIcon(state: ControlInstance["control_state"]) {
    if (state === "CONFORMANT") return <CheckCircle2 size={18} color="#15803d" />;
    if (state === "OBSERVED") return <AlertTriangle size={18} color="#b91c1c" />;
    if (state === "INCOMPLETE") return <Clock size={18} color="#a16207" />;
    if (state === "DEFERRED") return <Pause size={18} color="#a16207" />;
    if (state === "NOT_APPLICABLE") return <XCircle size={18} color="#475569" />;
    return <Circle size={18} color="#64748b" />;
  }

  function renderStateBadgeClass(state: ControlInstance["control_state"]): string {
    if (state === "CONFORMANT") return "ok";
    if (state === "OBSERVED") return "danger";
    if (state === "INCOMPLETE" || state === "DEFERRED") return "warn";
    return "neutral";
  }

  return (
    <div className="role-view">
      {subTab === "recorrido" && (
        <>
          {!session ? (
            <section className="card">
              <h2>Nueva inspección en terreno</h2>
              <p className="muted-text" style={{ marginTop: 0 }}>
                Elige unidad y recintos para congelar los controles obligatorios
                del protocolo.
              </p>

              {!preloadedAt && (
                <div className="banner warn" style={{ marginTop: 12 }}>
                  <WifiOff size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                  <div style={{ flex: 1 }}>
                    <div>Sin precarga local todavía.</div>
                    <button
                      type="button"
                      className="btn btn-compact btn-warn"
                      style={{ marginTop: 8 }}
                      onClick={onPrepareOffline}
                      disabled={!online}
                    >
                      Preparar visita sin señal
                    </button>
                  </div>
                </div>
              )}

              <div className="field" style={{ marginTop: 12 }}>
                <label htmlFor="inp-unit-id">Unidad o departamento</label>
                <input
                  id="inp-unit-id"
                  value={unitId}
                  onChange={(e) => onUnitIdChange(e.target.value)}
                  placeholder="Ej. DEPTO-302"
                />
              </div>

              <div className="field">
                <label htmlFor="inp-inspector-id">Nombre del inspector</label>
                <input
                  id="inp-inspector-id"
                  value={inspectorId}
                  onChange={(e) => onInspectorIdChange(e.target.value)}
                  placeholder="Tu nombre"
                />
              </div>

              <div className="room-grid origin-toggle" aria-label="Origen de la inspección" role="group">
                <button type="button" className={fromPlan ? "room-tile" : "room-tile active"}
                  aria-pressed={!fromPlan} onClick={() => setFromPlan(false)}>
                  <LayoutGrid size={18} aria-hidden="true" />
                  Selección manual
                </button>
                <button type="button" className={fromPlan ? "room-tile active" : "room-tile"}
                  aria-pressed={fromPlan} disabled={!protocols} onClick={() => setFromPlan(true)}>
                  <FileText size={18} aria-hidden="true" />
                  Desde plano PDF
                </button>
              </div>
              {fromPlan && protocols ? (
                <PlanImport protocols={protocols} unit={unitId} start={onStartSession}/>
              ) : <>
              <div className="field">
                <label>Recintos incluidos</label>
                <div className="room-grid">
                  {protocols ? (
                    Object.entries(protocols.rooms).map(([code, room]) => {
                      const active = selectedRooms.includes(code);
                      return (
                        <button
                          key={code}
                          type="button"
                          className={`room-tile ${active ? "active" : ""}`}
                          aria-pressed={active}
                          onClick={() => onToggleRoom(code)}
                        >
                          <span>{room.room_name}</span>
                          <span className={`badge ${active ? "info" : "neutral"}`}>
                            {room.steps.length} paso{room.steps.length === 1 ? "" : "s"}
                          </span>
                        </button>
                      );
                    })
                  ) : (
                    <div className="muted-text">
                      Conéctate y prepara la visita para cargar los recintos.
                    </div>
                  )}
                </div>
              </div>

              <button
                type="button"
                className="btn btn-primary btn-block"
                style={{ minHeight: 54 }}
                onClick={() => onStartSession()}
                disabled={selectedRooms.length === 0 || !protocols}
              >
                <Play size={18} />
                Empezar recorrido
              </button>
              </>}
            </section>
          ) : (
            <>
              <section className="session-bar" aria-label="Progreso de la visita">
                <div className="session-bar-top">
                  <div>
                    <span className="session-unit">{session.session.unit_id}</span>
                    {session.session.plan && <small> · Plano {session.session.plan.filename} · Rev. {session.session.plan.revision}</small>}
                    <span className="session-step-label">
                      {" "}
                      · Paso {currentStepNumber} de {session.controls.length}
                    </span>
                  </div>
                  <button
                    type="button"
                    className="btn btn-compact btn-ghost"
                    onClick={onTogglePause}
                  >
                    {session.session.status === "PAUSED" ? (
                      <>
                        <Play size={14} /> Retomar
                      </>
                    ) : (
                      <>
                        <Pause size={14} /> Pausar
                      </>
                    )}
                  </button>
                </div>
                <div className="progress-track" role="progressbar" aria-valuenow={progressPct} aria-valuemin={0} aria-valuemax={100}>
                  <div className={`progress-fill ${progressPct === 100 ? "complete" : ""}`} style={{ width: `${progressPct}%` }} />
                </div>
                {sessionTrackerItems.length > 0 && (
                  <div className="ag-session-tracker">
                    <TrackerStrip
                      items={sessionTrackerItems}
                      ariaLabel="Controles del recorrido; toca un bloque para ir directo"
                      onSelect={(id) => {
                        setSecondaryAction(null);
                        setShowNoteInput(false);
                        onSelectControl(id);
                      }}
                    />
                  </div>
                )}
              </section>

              {session.session.status === "PAUSED" && (
                <div className="banner warn">
                  <Pause size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                  <div className="row-between" style={{ flex: 1 }}>
                    <span>Visita pausada y guardada en este equipo.</span>
                    <button
                      type="button"
                      className="btn btn-compact btn-primary"
                      onClick={onTogglePause}
                    >
                      Retomar ahora
                    </button>
                  </div>
                </div>
              )}

              {activeCtrl ? (
                (() => {
                  const catMeta = getTaskCategory(activeCtrl);
                  const visualGuide = getVisualGuideForItem(activeCtrl);
                  const providedSet = new Set(activeCtrl.provided_evidence);
                  if (tapCapture) providedSet.add("AUDIO_TAP");
                  if (acceptablePhotos.length > 0) providedSet.add("PHOTO");
                  if (physicalConfirmed) providedSet.add("PHYSICAL_CONFIRM");
                  // PHYSICAL_CONFIRM no se pide aparte: tocar "Está bien" es la confirmación humana.
                  const missingEvidence = activeCtrl.required_evidence.filter(
                    (ev) => ev !== "PHYSICAL_CONFIRM" && !providedSet.has(ev)
                  );
                  const allRequiredDone = missingEvidence.length === 0;
                  const hasRejectedPhoto = photoChecks.some((p) => !p.isAcceptable);
                  const defs = protocols?.normative_checks?.[activeCtrl.step_code] ?? [];
                  const blocker = measurementBlocker(evaluateStep(defs, normativeInputs), activeCtrl.required_evidence.includes("PHOTO"));
                  const bedroom = activeCtrl.step_code === BEDROOM_STEP;
                  const visualElements = bedroomGuideElements(activeCtrl.step_code, photoChecks);
                  const pendingCapture = photoChecks.some(
                    (p) => p.reviewPending && p.visualValidationStatus !== "pending_sync"
                  );
                  const hasOfflineSyncPhoto = photoChecks.some(
                    (p) => p.visualValidationStatus === "pending_sync"
                  );
                  const requiresRecapturePending =
                    acceptablePhotos.length === 0 &&
                    (Boolean(activeCtrl.requires_recapture) ||
                      Object.keys(activeCtrl.evidence_urls ?? {}).some((k) =>
                        k.startsWith("PENDING_PHOTO_")
                      ));
                  const pendingEvidence = pendingCapture || requiresRecapturePending;
                  const canMarkOk = !pendingEvidence && allRequiredDone && !hasRejectedPhoto && !recording && !blocker;
                  const okHint = recording
                    ? "Espera a que termine la grabación del golpe."
                    : activeCtrl.requires_recapture && acceptablePhotos.length === 0
                      ? "La foto anterior fue rechazada. Toma una nueva foto guiándote por la Guía Visual."
                      : pendingEvidence
                        ? "Foto pendiente de revisión. Repite la toma para marcar Está bien."
                        : hasRejectedPhoto
                          ? "Una foto salió movida. Repítela o quítala."
                          : missingEvidence.includes("PHOTO") && missingEvidence.includes("AUDIO_TAP")
                            ? "Falta grabar el golpe y tomar la foto."
                            : missingEvidence.includes("PHOTO")
                              ? "Falta tomar la foto."
                              : missingEvidence.includes("AUDIO_TAP")
                                ? "Falta grabar el golpe."
                                : blocker;
                  let proactive: {
                    kind: "warn" | "info" | "ok";
                    text: string;
                    canPrepareFinding?: boolean;
                  } | null = null;
                  const rejectedPhoto = photoChecks.find((p) => !p.isAcceptable);
                  if (rejectedPhoto) {
                    proactive = {
                      kind: "warn",
                      text: `${formatPhotoIssues(rejectedPhoto.issues)}. Repite la foto o quítala.`,
                    };
                  } else if (tapCapture?.comparison === "DIFFERENT") {
                    proactive = {
                      kind: "warn",
                      text: tapCapture.message,
                      canPrepareFinding: true,
                    };
                  } else if (tapCapture?.comparison === "NO_REFERENCE") {
                    proactive = {
                      kind: "info",
                      text: tapCapture.message,
                    };
                  } else if (hasOfflineSyncPhoto && canMarkOk) {
                    proactive = {
                      kind: "info",
                      text: "Foto guardada localmente (pending_sync). Se verificará al recuperar conexión.",
                    };
                  } else if (canMarkOk) {
                    proactive = {
                      kind: "ok",
                      text: "Evidencia lista. Si todo se ve bien, toca Está bien.",
                    };
                  }

                  return (
                    <section
                      key={activeCtrl.instance_id}
                      className={`task-card task-enter ${catMeta.className}${visualGuide ? " task-with-guide" : ""}`}
                      aria-label={`Control activo: ${activeCtrl.title}`}
                    >
                      <div className="task-capture-section">
                      <div className="ag-task-header-block">
                        <div className="task-meta-row">
                          <span className="task-meta-mono">
                            {(activeCtrl.room_label || formatRoomName(activeCtrl.room_code, protocols)).toUpperCase()} · {String(currentStepNumber).padStart(2, "0")}/{String(session.controls.length).padStart(2, "0")}
                          </span>
                          <div className="row-gap">
                            <span className="task-cat-badge">
                              {renderCategoryIcon(catMeta.category)}
                              {catMeta.label}
                            </span>
                            <span
                              className={`badge ${
                                activeCtrl.severity === "CRITICAL" ? "danger" : "warn"
                              }`}
                            >
                              {formatSeverity(activeCtrl.severity)}
                            </span>
                          </div>
                        </div>

                        <div className="task-title-row">
                          <h2 className="task-title">{activeCtrl.title}</h2>
                          <button
                            type="button"
                            className="btn-speak"
                            onClick={() => onSpeakPrompt(activeCtrl.voice_prompt)}
                          >
                            <Volume2 size={16} />
                            Escuchar
                          </button>
                        </div>

                        <p className="task-prompt">{activeCtrl.voice_prompt}</p>

                        {activeCtrl.tolerance_ref && (
                          <div className="tolerance-box">
                            <strong>Referencia CDT:</strong> {activeCtrl.tolerance_ref}
                          </div>
                        )}
                      </div>

                      {defs.length > 0 && (
                        <NormativeCheckPanel
                          key={activeCtrl.instance_id}
                          defs={defs}
                          inputs={normativeInputs}
                          notice={protocols?.normative_exam?.notice ?? null}
                          onChange={onNormativeInputsChange}
                          bedroom={bedroom}
                          visualElements={visualElements}
                          requiresPhoto={activeCtrl.required_evidence.includes("PHOTO")}
                          inspectionConfirmed={activeCtrl.control_state === "CONFORMANT" && !!activeCtrl.normative_checks?.length}
                        />
                      )}

                      <div className="ag-task-surface">
                        <div className="ag-surface-head">
                          <strong>Evidencia requerida</strong>
                          <span className={`badge ${allRequiredDone && !hasRejectedPhoto && !pendingEvidence ? "ok" : "warn"}`}>
                            {allRequiredDone && !hasRejectedPhoto && !pendingEvidence
                              ? "Lista"
                              : pendingEvidence
                                ? "En revisión"
                                : "Pendiente"}
                          </span>
                        </div>

                      <div
                        className="evidence-checklist"
                        aria-label="Evidencia requerida"
                      >
                        {activeCtrl.required_evidence.map((ev) => {
                          const done = providedSet.has(ev);
                          return (
                            <span
                              key={ev}
                              className={`evidence-chip ${done ? "done" : ""}`}
                            >
                              {done ? <Check size={14} /> : <Circle size={12} />}
                              {formatEvidenceKind(ev)}
                            </span>
                          );
                        })}
                      </div>

                      <div className="capture-stack">
                        {activeCtrl.required_evidence.includes("AUDIO_TAP") && (
                          <div>
                            <p className="muted-text">{TAP_DISTANCE_HINT} Usa la misma herramienta y superficie. Da entre 3 y 5 golpes firmes y separados en 5 segundos.</p>
                            <button type="button" className="capture-tile" disabled={recording}
                              onClick={() => onRecordTap(true)}>
                              {referenceReady ? "Cambiar cerámica de referencia" : "Primero: golpe de referencia (cerámica que sepas firme)"}
                            </button>
                            <button
                              type="button"
                              className={`capture-tile ${
                                recording
                                  ? "recording"
                                  : tapCapture
                                    ? tapCapture.comparison === "DIFFERENT"
                                      ? "warn"
                                      : "done"
                                    : ""
                              }`}
                              onClick={() => onRecordTap(false)}
                              disabled={recording}
                            >
                              <span className="capture-tile-icon" aria-hidden="true">
                                <Mic size={22} />
                              </span>
                              <span className="capture-tile-text">
                                <span className="capture-tile-title">
                                  {recording
                                    ? `Grabando golpes (${recordingSecondsLeft ?? 5} s)...`
                                    : tapCapture
                                      ? tapCapture.comparison === "DIFFERENT"
                                        ? "Suena distinto · grabar de nuevo"
                                        : tapCapture.comparison === "SIMILAR"
                                          ? "Suena similar · grabar de nuevo"
                                          : "Golpe guardado · grabar de nuevo"
                                      : activeCtrl.provided_evidence.includes("AUDIO_TAP")
                                        ? "Golpe ya guardado · grabar de nuevo"
                                        : "Grabar golpe (5 seg)"}
                                </span>
                                <span className="capture-tile-sub" aria-live="polite">
                                  {tapCapture
                                    ? tapCapture.message
                                    : activeCtrl.provided_evidence.includes("AUDIO_TAP")
                                      ? [
                                          activeCtrl.acoustic_check?.comparison_text ?? "Este punto ya tiene su golpe.",
                                          activeCtrl.acoustic_check?.decision_text ?? "",
                                          "Graba de nuevo solo si quieres reemplazarlo.",
                                        ].filter(Boolean).join(" ")
                                      : "Mantén el celular a un palmo y usa la herramienta para golpear."}
                                </span>
                              </span>
                            </button>
                            {tapCapture && tapCapture.comparison !== "NO_REFERENCE" && !recording && (
                              <div className="tap-decision" role="group" aria-label="¿Estás de acuerdo con lo que sugiere el golpe?">
                                <p className="muted-text">
                                  La app solo sugiere. ¿Estás de acuerdo con lo que escuchaste? Tu respuesta va al informe.
                                </p>
                                <div className="tap-decision-buttons">
                                  <button type="button"
                                    className={`btn btn-compact ${tapCapture.decision === "ACCEPTED" ? "btn-primary" : "btn-ghost"}`}
                                    aria-pressed={tapCapture.decision === "ACCEPTED"}
                                    onClick={() => onTapDecision("ACCEPTED")}>
                                    De acuerdo
                                  </button>
                                  <button type="button"
                                    className={`btn btn-compact ${tapCapture.decision === "REJECTED" ? "btn-primary" : "btn-ghost"}`}
                                    aria-pressed={tapCapture.decision === "REJECTED"}
                                    onClick={() => onTapDecision("REJECTED")}>
                                    No estoy de acuerdo
                                  </button>
                                </div>
                              </div>
                            )}
                          </div>
                        )}

                        <div>
                          {visualRejection && (
                            <div
                              className="banner danger"
                              role="alert"
                              aria-live="assertive"
                              style={{ marginBottom: 10 }}
                            >
                              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                              <div>
                                <strong>Foto rechazada:</strong>{" "}
                                {formatVisualRejectionAlert(visualRejection, activeCtrl.title)}
                                {visualRejection.retry_guidance && (
                                  <div style={{ marginTop: 4, fontSize: "0.86rem" }}>
                                    {visualRejection.retry_guidance}
                                  </div>
                                )}
                              </div>
                            </div>
                          )}
                          <input
                            id="inp-step-photo"
                            type="file"
                            accept="image/*"
                            multiple
                            capture="environment"
                            className="sr-only"
                            onChange={onPhotoPick}
                          />
                          {photoChecks.length === 0 ? (
                            <label className="capture-tile" htmlFor="inp-step-photo">
                              <span className="capture-tile-icon" aria-hidden="true">
                                <Camera size={22} />
                              </span>
                              <span className="capture-tile-text">
                                <span className="capture-tile-title">
                                  Tomar foto
                                </span>
                                <span className="capture-tile-sub" aria-live="polite">
                                  Usa buena luz y encuadra toda la zona.
                                </span>
                              </span>
                            </label>
                          ) : (
                            <div className="photo-multi-wrap">
                              <div className={`photo-evidence-grid ${photoChecks.length === 1 ? "single" : "multi"}`}>
                                {photoChecks.map((p, idx) => (
                                  <div
                                    key={`${p.previewUrl}-${idx}`}
                                    className={`photo-evidence-frame ${p.isAcceptable ? "ok" : "warn"}`}
                                  >
                                    <div className="photo-evidence-media">
                                      <img
                                        src={p.previewUrl}
                                        alt={`${activeCtrl.room_label || formatRoomName(activeCtrl.room_code, protocols)}, ${activeCtrl.title}, captura ${idx + 1}`}
                                      />
                                      <button
                                        type="button"
                                        className="photo-remove-btn"
                                        onClick={() => onRemovePhoto(idx)}
                                        aria-label={`Eliminar foto ${idx + 1}`}
                                      >
                                        ×
                                      </button>
                                    </div>
                                    {!p.reviewPending && !!p.visibleElements?.length && (
                                      <span className="photo-element-label">{p.visibleElements.map(element => VISIBLE_ELEMENT_LABELS[element]).join(", ")}</span>
                                    )}
                                    <div
                                      className={`photo-telemetry-bar ${p.isAcceptable && !p.reviewPending && !p.manualReview ? "ok" : "warn"}`}
                                      aria-live="polite"
                                    >
                                      {p.isAcceptable ? (
                                        <strong>
                                          {p.visualValidationStatus === "pending_sync"
                                            ? "Pendiente de sincronización"
                                            : p.reviewPending
                                              ? "Pendiente de revisión"
                                              : p.manualReview ? "Modo manual · sin IA" : "Foto lista"}
                                        </strong>
                                      ) : (
                                        <>
                                          <span>{formatPhotoIssues(p.issues)}</span>
                                          <strong>Repetir</strong>
                                        </>
                                      )}
                                    </div>
                                  </div>
                                ))}
                              </div>
                              {photoChecks.length < maxPhotos && (
                                <label htmlFor="inp-step-photo" className="photo-add-more-btn">
                                  <Camera size={15} aria-hidden="true" />
                                  Agregar otra foto ({photoChecks.length}/{maxPhotos})
                                </label>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                      </div>

                      </div>
                      {visualGuide && (
                        <VisualGuideCard
                          key={visualGuide.id}
                          guide={visualGuide}
                          highlighted={Boolean(visualRejection || (activeCtrl.requires_recapture && acceptablePhotos.length === 0))}
                        />
                      )}

                      <div className="task-decision-section">
                      <div className="ag-task-surface">
                        <span className="quick-chips-label">
                          Notas rápidas (un toque, sin teclado)
                        </span>
                        <div className="chips-grid">
                          {catMeta.quickChips.map((chip) => {
                            const active = inspectorText
                              .toLowerCase()
                              .includes(chip.toLowerCase());
                            return (
                              <button
                                key={chip}
                                type="button"
                                className={`chip-btn ${active ? "active" : ""}`}
                                aria-pressed={active}
                                onClick={() => appendQuickChip(chip)}
                              >
                                {chip}
                              </button>
                            );
                          })}
                          {!showNoteInput && !inspectorText && (
                            <button
                              type="button"
                              className="chip-btn chip-btn-manual"
                              onClick={() => setShowNoteInput(true)}
                            >
                              <Plus size={15} aria-hidden="true" />
                              Nota manual
                            </button>
                          )}
                        </div>

                        {(showNoteInput || inspectorText) && (
                          <div className="field" style={{ marginTop: 8 }}>
                            <label htmlFor="txt-inspector-note">
                              Observación del inspector
                            </label>
                            <textarea
                              id="txt-inspector-note"
                              rows={2}
                              value={inspectorText}
                              onChange={(e) => onInspectorTextChange(e.target.value)}
                              placeholder="Describe lo observado..."
                            />
                          </div>
                        )}
                      </div>

                      <div className="copilot-dock" aria-label="Asistente por voz Push-to-Talk">
                        <div className="copilot-head">
                          <div className="copilot-identity">
                            <img
                              src="/aguila-avatar.jpg"
                              alt="Copiloto Águila"
                              width={44}
                              height={44}
                              className="copilot-avatar"
                            />
                            <div>
                              <span className="copilot-label">Copiloto Águila</span>
                              <span className="copilot-sub">Voz en terreno</span>
                            </div>
                          </div>
                          <button
                            type="button"
                            className={`copilot-mode-btn ${showAskInput ? "active" : ""}`}
                            aria-expanded={showAskInput}
                            aria-label={showAskInput ? "Ocultar entrada de texto" : "Escribir consulta sin micrófono"}
                            onClick={() => setShowAskInput((prev) => !prev)}
                          >
                            <Keyboard size={14} aria-hidden="true" />
                            {showAskInput ? "Cerrar" : "Escribir"}
                          </button>
                        </div>
                        {proactive && (
                          <div
                            className={`copilot-proactive ${proactive.kind}`}
                            role="status"
                            aria-live="polite"
                          >
                            <p style={{ margin: 0 }}>{proactive.text}</p>
                            <div className="copilot-proactive-actions">
                              <button
                                type="button"
                                className="btn btn-compact btn-ghost"
                                onClick={() => onSpeakPrompt(proactive.text)}
                              >
                                <Volume2 size={14} aria-hidden="true" />
                                Escuchar consejo
                              </button>
                              {proactive.canPrepareFinding && (
                                <button
                                  type="button"
                                  className="btn btn-compact btn-warn"
                                  onClick={() => {
                                    const note =
                                      "Sonido diferente a la referencia. Se solicita revisión adicional de la instalación.";
                                    appendQuickChip(note);
                                    setPendingVoiceOutcome("OBSERVED");
                                  }}
                                >
                                  <AlertTriangle size={14} aria-hidden="true" />
                                  Marcar problema
                                </button>
                              )}
                            </div>
                          </div>
                        )}
                        <div className="copilot-quick-queries" aria-label="Consultas normativas rápidas">
                          {[
                            { tag: "CDT", q: "¿Tolerancia cerámica soplada y ceja?" },
                            { tag: "RIC", q: "¿Enchufes permitidos cerca de ducha?" },
                            { tag: "RIDAA", q: "¿Prueba de presión manómetro RIDAA?" },
                          ].map(({ tag, q }) => (
                            <button
                              key={q}
                              type="button"
                              className="norm-query-btn"
                              disabled={asking || !online}
                              onClick={() => void handleQuickNormQuery(q, false)}
                            >
                              <span className="norm-query-text">{q}</span>
                              <span className="norm-query-tag">
                                {tag}
                                <ChevronRight size={14} aria-hidden="true" />
                              </span>
                            </button>
                          ))}
                        </div>
                        {tapCapture && (
                          <button
                            type="button"
                            className="norm-query-btn"
                            style={{ marginBottom: 6 }}
                            disabled={!online || asking || listening}
                            onClick={() => void handleQuickNormQuery(
                              "Analiza el resultado del golpe acústico en cerámica de este control según CDT-CER-01 y dime qué verificar.",
                              attachPhoto && acceptablePhotos.length > 0
                            )}
                          >
                            <span className="norm-query-text">Interpretar golpe acústico con Águila</span>
                            <span className="norm-query-tag">
                              DSP
                              <ChevronRight size={14} aria-hidden="true" />
                            </span>
                          </button>
                        )}
                        {acceptablePhotos.length > 0 && (
                          <div className="copilot-vision-box">
                            <button
                              type="button"
                              className="norm-query-btn"
                              disabled={!online || asking || listening}
                              onClick={() => void handleQuickNormQuery(
                                `Describe qué se ve en ${acceptablePhotos.length > 1 ? `las ${acceptablePhotos.length} fotos` : "la foto"} de este control, posibles anomalías y qué debo comprobar en terreno.`,
                                true
                              )}
                            >
                              <span className="norm-query-text" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                                <Eye size={15} aria-hidden="true" />
                                Consultar {acceptablePhotos.length > 1 ? `${acceptablePhotos.length} fotos` : "foto"} con el agente visual
                              </span>
                              <span className="norm-query-tag">
                                VLM
                                <ChevronRight size={14} aria-hidden="true" />
                              </span>
                            </button>
                            <label className="copilot-attach-row">
                              <input
                                type="checkbox"
                                checked={attachPhoto}
                                disabled={asking || listening || !online}
                                onChange={(e) => setAttachPhoto(e.target.checked)}
                              />
                              <span>
                                Adjuntar {acceptablePhotos.length > 1 ? `estas ${acceptablePhotos.length} fotos` : "esta foto"} a mis consultas por voz o texto
                              </span>
                            </label>
                            <small className="copilot-attach-note">
                              {online
                                ? "La consulta visual solo ofrece orientación; no certifica adherencia ni cumplimiento."
                                : "Sin conexión. La consulta visual requiere red."}
                            </small>
                          </div>
                        )}
                        <button
                          type="button"
                          className={`ptt-btn ${listening ? "listening" : ""}`}
                          onClick={() => void handlePushToTalk()}
                          disabled={asking}
                          aria-pressed={listening}
                        >
                          <Mic size={20} aria-hidden="true" />
                          {listening
                            ? "Detener y enviar audio"
                            : asking
                              ? "Consultando a Águila…"
                              : "Hablar con Águila"}
                        </button>
                        {showAskInput && (
                          <form
                            className="copilot-ask-row"
                            onSubmit={(e) => {
                              e.preventDefault();
                              const q = askText.trim();
                              if (!q || asking) return;
                              setAskText("");
                              void handleQuickNormQuery(q);
                            }}
                          >
                            <label htmlFor="copilot-ask-input" className="sr-only">
                              Consultar norma o dar instrucción por texto
                            </label>
                            <input
                              id="copilot-ask-input"
                              value={askText}
                              autoFocus
                              onChange={(e) => setAskText(e.target.value)}
                              placeholder="Ej. ¿altura lavamanos OGUC?"
                            />
                            <button
                              type="submit"
                              className="btn btn-compact btn-primary"
                              disabled={asking || !askText.trim() || !online}
                            >
                              Consultar
                            </button>
                          </form>
                        )}
                        {asking && (
                          <div className="copilot-thinking" role="status" aria-live="polite">
                            <div className="copilot-thinking-head">
                              <Loader2 size={16} className="spin" aria-hidden="true" />
                              <span>Águila pensando...</span>
                            </div>
                            <ol className="copilot-thinking-steps">
                              {THINKING_STAGES.map((label, idx) => (
                                <li
                                  key={label}
                                  className={
                                    idx < thinkingStage
                                      ? "is-done"
                                      : idx === thinkingStage
                                        ? "is-active"
                                        : "is-pending"
                                  }
                                >
                                  {label}
                                </li>
                              ))}
                            </ol>
                          </div>
                        )}
                        {copilotReply && (
                          <div className="copilot-reply" role="status" aria-live="polite">
                            <p style={{ margin: 0 }}>{copilotReply}</p>
                            {copilotEngine && (
                              <span className="copilot-engine-tag">
                                {imageModel ? `Respuesta con foto · ${imageModel}`
                                  : copilotEngine === "REMOTE_LLM"
                                  ? "Respuesta remota sin foto"
                                  : copilotEngine === "LOCAL_OFFLINE"
                                    ? "Router local sin conexión"
                                    : "Catálogo local determinista"}
                              </span>
                            )}
                          </div>
                        )}
                        {!asking && copilotTrace.length > 0 && (
                          <details className="copilot-trace">
                            <summary className="copilot-trace-summary">
                              <span className="copilot-trace-title">
                                <Cpu size={14} aria-hidden="true" />
                                Razonamiento del agente · {copilotTrace.length} pasos
                              </span>
                              <span className="copilot-trace-meta">
                                {copilotLatencyMs !== null && (
                                  <span className="trace-ms">{copilotLatencyMs} ms</span>
                                )}
                                <ChevronRight size={14} className="copilot-trace-chevron" aria-hidden="true" />
                              </span>
                            </summary>
                            <ol className="copilot-trace-list">
                              {copilotTrace.map((item, idx) => (
                                <li key={`${item.step}-${idx}`}>
                                  <span className={`trace-dot ${item.status}`} aria-hidden="true" />
                                  <div className="trace-body">
                                    <div className="trace-head">
                                      <strong>{item.step}</strong>
                                      {typeof item.duration_ms === "number" && (
                                        <span className="trace-ms">{item.duration_ms} ms</span>
                                      )}
                                    </div>
                                    <p>{item.detail}</p>
                                  </div>
                                </li>
                              ))}
                            </ol>
                          </details>
                        )}
                        {copilotSafetyNotice && (
                          <div className="copilot-safety" role="alert">
                            <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                            <span>{copilotSafetyNotice}</span>
                          </div>
                        )}
                        {copilotCitations.length > 0 && (
                          <div className="copilot-citations" aria-label="Referencias normativas">
                            {copilotCitations.map((c) => (
                              <div key={c.rule_id} className="citation-card">
                                <div className="row-between">
                                  <strong>
                                    {c.rule_id} · {c.article}
                                  </strong>
                                  <span className="badge warn">
                                    {c.is_draft ? "Borrador referencial" : "Validada"}
                                  </span>
                                </div>
                                <span>{c.snippet}</span>
                              </div>
                            ))}
                            {copilotNormNotice && (
                              <p className="copilot-norm-notice">
                                <strong>Examen normativo de referencia.</strong>{" "}
                                {copilotNormNotice}
                              </p>
                            )}
                          </div>
                        )}
                        {copilotResume && (
                          <p className="copilot-resume">{copilotResume}</p>
                        )}
                        {pendingVoiceOutcome && (
                          <div className="copilot-confirm">
                            <div className="copilot-confirm-actions">
                              <button
                                type="button"
                                className="btn btn-compact btn-ghost"
                                onClick={() => setPendingVoiceOutcome(null)}
                              >
                                Cancelar
                              </button>
                              <button
                                type="button"
                                className={`btn btn-compact ${
                                  pendingVoiceOutcome === "CONFORMANT"
                                    ? "btn-ok"
                                    : "btn-danger"
                                }`}
                                disabled={pendingVoiceOutcome === "CONFORMANT" && !canMarkOk}
                                onClick={() =>
                                  handleActionAndReset(pendingVoiceOutcome)
                                }
                              >
                                Confirmar:{" "}
                                {pendingVoiceOutcome === "CONFORMANT"
                                  ? "Está bien"
                                  : "Tiene problema"}
                              </button>
                            </div>
                          </div>
                        )}
                      </div>

                      <div className="ag-decision-dock">
                      {!canMarkOk && okHint && (
                        <p id="ok-hint" className="ok-hint" role="status" aria-live="polite">
                          {okHint}
                        </p>
                      )}
                      <div className="thumb-decisions">
                        <button
                          type="button"
                          className="btn btn-ok"
                          disabled={!canMarkOk}
                          aria-describedby={!canMarkOk && okHint ? "ok-hint" : undefined}
                          onClick={() => handleActionAndReset("CONFORMANT")}
                        >
                          <CheckCircle2 size={20} />
                          Está bien
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger"
                          onClick={() => handleActionAndReset("OBSERVED")}
                        >
                          <AlertTriangle size={20} />
                          Tiene problema
                        </button>
                      </div>

                      {pendingCapture && (
                        <button type="button" className="btn btn-compact btn-ghost"
                          disabled={recording} onClick={() => handleActionAndReset("INCOMPLETE")}>
                          Guardar foto y dejar pendiente
                        </button>
                      )}
                      <div className="secondary-decisions">
                        <button
                          type="button"
                          className="btn btn-compact btn-ghost"
                          onClick={() =>
                            setSecondaryAction((prev) =>
                              prev === "DEFERRED" ? null : "DEFERRED"
                            )
                          }
                        >
                          <Clock size={15} />
                          Saltar por ahora
                        </button>
                        <button
                          type="button"
                          className="btn btn-compact btn-ghost"
                          onClick={() =>
                            setSecondaryAction((prev) =>
                              prev === "NOT_APPLICABLE" ? null : "NOT_APPLICABLE"
                            )
                          }
                        >
                          <XCircle size={15} />
                          No aplica
                        </button>
                      </div>

                      {secondaryAction && (
                        <div className="inline-drawer">
                          <h3 style={{ marginBottom: 8 }}>
                            {secondaryAction === "DEFERRED"
                              ? "¿Por qué lo saltas?"
                              : "¿Por qué no aplica?"}
                          </h3>
                          <div className="chips-grid">
                            {(activeCtrl.step_code === "BANO_ACCESIBLE"
                              ? ["Baño no accesible", ...SECONDARY_REASON_CHIPS]
                              : SECONDARY_REASON_CHIPS
                            ).map((chip) => (
                              <button
                                key={chip}
                                type="button"
                                className={`chip-btn ${
                                  reasonText === chip ? "active" : ""
                                }`}
                                onClick={() => onReasonTextChange(chip)}
                              >
                                {chip}
                              </button>
                            ))}
                          </div>
                          <div className="field">
                            <label htmlFor="inp-reason">Detalle</label>
                            <input
                              id="inp-reason"
                              value={reasonText}
                              onChange={(e) => onReasonTextChange(e.target.value)}
                              placeholder="Ej. sin agua en red / recinto cerrado"
                            />
                          </div>
                          <div className="thumb-decisions" style={{ marginTop: 8 }}>
                            <button
                              type="button"
                              className="btn btn-ghost"
                              onClick={() => setSecondaryAction(null)}
                            >
                              Cancelar
                            </button>
                            <button
                              type="button"
                              className="btn btn-warn"
                              onClick={() => handleActionAndReset(secondaryAction)}
                            >
                              Confirmar
                            </button>
                          </div>
                        </div>
                      )}
                      </div>
                      </div>
                    </section>
                  );
                })()
              ) : null}
            </>
          )}
        </>
      )}

      {subTab === "resumen" && (
        <>
          {!session ? (
            <section className="card">
              <div className="empty-state">
                <span className="empty-state-icon" aria-hidden="true">
                  <ClipboardList size={26} />
                </span>
                <h2>Sin visita activa</h2>
                <p className="muted-text" style={{ margin: 0 }}>
                  Inicia un recorrido guiado para ver métricas y mapa de pasos.
                </p>
                <button
                  type="button"
                  className="btn btn-primary"
                  style={{ marginTop: 8 }}
                  onClick={() => setSubTab("recorrido")}
                >
                  Ir al recorrido
                </button>
              </div>
            </section>
          ) : (
            <>
              <section className="card">
                <div className="row-between">
                  <h2>Resumen · {session.session.unit_id}</h2>
                  <span className="badge info">
                    Protocolo v{session.session.protocol_version}
                  </span>
                </div>
                {endOfWalk && session.metrics.pending_p > 0 && (
                  <p className="banner warn" role="status">
                    Fin del recorrido. Quedan controles pendientes de evidencia o validación.
                    Puedes retomarlos en la lista o enviar un informe parcial.
                  </p>
                )}
                <div className="metrics-grid">
                  <div className="metric-box">
                    <div className="metric-val">
                      {session.metrics.completeness_label}
                    </div>
                    <div className="metric-lbl">Completitud</div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-val">
                      {session.metrics.compliance_label}
                    </div>
                    <div className="metric-lbl">Cumplimiento</div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-val">
                      {session.metrics.evaluated_e}/{session.metrics.applicable_a}
                    </div>
                    <div className="metric-lbl">Evaluados</div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-val">{session.metrics.pending_p}</div>
                    <div className="metric-lbl">Pendientes</div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-val">{session.metrics.observed_o}</div>
                    <div className="metric-lbl">Hallazgos</div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-val">
                      {session.metrics.not_applicable_na}
                    </div>
                    <div className="metric-lbl">No aplica</div>
                  </div>
                </div>
              </section>

              <section className="card">
                <h3>Pasos del recorrido ({session.controls.length})</h3>
                <div className="step-list">
                  {session.controls.map((ctrl) => (
                    <button
                      key={ctrl.instance_id}
                      type="button"
                      className="step-row"
                      onClick={() => {
                        onSelectControl(ctrl.instance_id);
                        setSecondaryAction(null);
                        setShowNoteInput(false);
                        setSubTab("recorrido");
                      }}
                    >
                      <div className="row-gap" style={{ minWidth: 0, flexWrap: "nowrap" }}>
                        <span aria-hidden="true" style={{ flexShrink: 0 }}>
                          {renderStateIcon(ctrl.control_state)}
                        </span>
                        <div style={{ minWidth: 0 }}>
                          <div className="step-row-title">{ctrl.title}</div>
                          <div className="step-row-sub">
                            {ctrl.room_label || formatRoomName(ctrl.room_code, protocols)}
                            {ctrl.deferred_reason ? ` · ${ctrl.deferred_reason}` : ""}
                          </div>
                        </div>
                      </div>
                      <span
                        className={`badge ${renderStateBadgeClass(ctrl.control_state)}`}
                      >
                        {formatControlState(ctrl.control_state)}
                      </span>
                    </button>
                  ))}
                </div>
              </section>

              <section className="card">
                <button
                  type="button"
                  className="btn btn-primary btn-block"
                  style={{ minHeight: 54 }}
                  onClick={onRequestReport}
                >
                  <Send size={18} />
                  {session.metrics.pending_p === 0
                    ? "Enviar informe"
                    : "Enviar informe parcial"}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-block"
                  style={{ marginTop: 8 }}
                  onClick={() => {
                    onClearSession();
                    setSubTab("recorrido");
                  }}
                >
                  Cambiar a nueva visita
                </button>
              </section>
            </>
          )}

          <section className="card">
            <button
              type="button"
              className="accordion-btn"
              aria-expanded={showOfflineTools}
              onClick={() => setShowOfflineTools((prev) => !prev)}
            >
              <span className="row-gap">
                <WifiOff size={18} />
                Modo sin señal y sincronización
              </span>
              {showOfflineTools ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
            </button>
            {showOfflineTools && (
              <div style={{ marginTop: 12 }}>
                <p className="muted-text" style={{ marginTop: 0 }}>
                  {preloadedAt
                    ? `Protocolo v${protocols?.protocol_version} guardado en el equipo.`
                    : "Aún no hay precarga local en este dispositivo."}
                  {" "}Operaciones pendientes en cola: <strong>{pendingOpsCount}</strong>.
                </p>
                {!assignment && (
                  <div className="banner warn">
                    Falta asignar Encargado de Obra en esta faena.
                  </div>
                )}
                <div className="row-gap">
                  <button
                    type="button"
                    className="btn"
                    onClick={onPrepareOffline}
                    disabled={!online}
                  >
                    Preparar visita offline
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={onSyncOutbox}
                    disabled={!online}
                  >
                    <RefreshCw size={16} />
                    Sincronizar ahora
                  </button>
                </div>
              </div>
            )}
          </section>
        </>
      )}

      <nav className="bottom-nav" aria-label="Navegación Inspector">
        <div className="bottom-nav-inner">
          <button
            type="button"
            disabled={endOfWalk}
            className={`nav-item ${subTab === "recorrido" ? "active" : ""}`}
            onClick={() => setSubTab("recorrido")}
          >
            <ClipboardList size={18} />
            <span>01 · Recorrido</span>
          </button>
          <button
            type="button"
            className={`nav-item ${subTab === "resumen" ? "active" : ""}`}
            onClick={() => setSubTab("resumen")}
          >
            <FileCheck2 size={18} />
            <span>02 · Resumen</span>
            {session && session.metrics.pending_p > 0 && (
              <span className="nav-badge">{session.metrics.pending_p}</span>
            )}
          </button>
        </div>
      </nav>
    </div>
  );
}
