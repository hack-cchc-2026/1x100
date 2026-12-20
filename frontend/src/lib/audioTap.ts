import { analyzeTaps, summarizeSpectrum, type TapRejection } from "./tapSpectrum";

export const TAP_DURATION_MS = 5000;
export const TAP_DURATION_SECONDS = 5;

/** Distancia aproximada, comprobable sin huincha (mismo texto que el backend). */
export const TAP_DISTANCE_HINT = "Pon el celular a un palmo de la cerámica (mano abierta, del pulgar al meñique).";

/** Explica por qué no sirvió una grabación y qué hacer, en palabras simples. */
export const TAP_REJECTION_MESSAGE: Record<TapRejection, string> = {
  TOO_SHORT: "La grabación salió muy corta. Vuelve a grabar los 5 segundos completos.",
  SATURATED: "El golpe sonó demasiado fuerte para el micrófono. Aleja el celular a dos palmos de la cerámica y vuelve a grabar.",
  TOO_FEW: "Se escucharon menos de 3 golpes. Pon el celular a un palmo de la cerámica y da 3 a 5 golpes firmes, separados.",
  UNEVEN: "Los golpes sonaron muy distintos entre sí. Golpea siempre en el mismo punto, con la misma fuerza, y vuelve a grabar.",
};

export class TapRejectedError extends Error {
  constructor(public readonly rejection: TapRejection) {
    super(TAP_REJECTION_MESSAGE[rejection]);
  }
}

export type TapDecision = "ACCEPTED" | "REJECTED";

export interface TapCaptureResult {
  wavBlob: Blob;
  profile: number[];
  rate: number;
  message: string;
  comparison?: "SIMILAR" | "DIFFERENT" | "NO_REFERENCE";
  referenceId?: string;
  distance?: number;
  lowBandRatio?: number;
  centroidHz?: number;
  durationSeconds?: number;
  /** Lo que el inspector opina de la sugerencia (la app sugiere, la persona decide). */
  decision?: TapDecision;
  /** Cuantos golpes se detectaron en la grabación. */
  taps?: number;
}

function encodeWavPcm16(samples: Float32Array, sampleRate: number): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (off: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, samples.length * 2, true);
  let off = 44;
  for (let i = 0; i < samples.length; i++, off += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}

/** Graba 5 segundos de golpes acusticos con cuenta regresiva opcional y extrae perfil FFT. */
export async function recordTap(
  onTick?: (remainingSeconds: number) => void
): Promise<TapCaptureResult> {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("Usa HTTPS o localhost para grabar.");
  const ctx = new AudioContext();
  let stream: MediaStream | undefined;
  let tickTimer: number | undefined;
  try {
    await ctx.resume();
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
    });
    const source = ctx.createMediaStreamSource(stream);
    const recorder = ctx.createScriptProcessor(2048, 1, 1);
    const chunks: Float32Array[] = [];
    recorder.onaudioprocess = (e) => chunks.push(e.inputBuffer.getChannelData(0).slice());
    source.connect(recorder);
    recorder.connect(ctx.destination);

    let remaining = TAP_DURATION_SECONDS;
    onTick?.(remaining);
    tickTimer = window.setInterval(() => {
      remaining = Math.max(1, remaining - 1);
      onTick?.(remaining);
    }, 1000);

    await new Promise((resolve) => setTimeout(resolve, TAP_DURATION_MS));
    recorder.disconnect();
    source.disconnect();

    const samples = new Float32Array(chunks.reduce((n, c) => n + c.length, 0));
    let offset = 0;
    for (const c of chunks) {
      samples.set(c, offset);
      offset += c.length;
    }
    const analysis = analyzeTaps(samples, ctx.sampleRate);
    if ("rejection" in analysis) throw new TapRejectedError(analysis.rejection);
    const profile = analysis.profile;
    const summary = summarizeSpectrum(profile);
    return {
      wavBlob: encodeWavPcm16(samples, ctx.sampleRate),
      profile,
      rate: ctx.sampleRate,
      message: "Golpes registrados.",
      taps: analysis.taps,
      lowBandRatio: summary.lowBandRatio,
      centroidHz: summary.centroidHz,
      durationSeconds: TAP_DURATION_SECONDS,
    };
  } finally {
    if (tickTimer !== undefined) window.clearInterval(tickTimer);
    stream?.getTracks().forEach((t) => t.stop());
    await ctx.close();
  }
}

export const recordTap3Seconds = () => recordTap();
