export const PHOTO_ANALYSIS_MAX_DIM = 640;
export const PHOTO_MIN_SHARPNESS = 60;
export const PHOTO_MOTION_BLUR_RATIO = 0.25;
export const PHOTO_MOTION_MIN_AXIS_GRADIENT = 10;
export const PHOTO_MOTION_MAX_SHARPNESS = 160;

export interface PhotoQualityMetrics {
  sharpness: number;
  brightness: number;
  motionRatio: number;
  isAcceptable: boolean;
  issues: string[];
}

export interface ClientPhotoCheck {
  manualReview?: boolean;
  reviewPending?: boolean;
  reviewMessage?: string;
  visibleElements?: import("./bedroomVisualGuide").VisibleElement[];
  visualValidationStatus?: "pending_sync" | "aligned" | "rejected_evidence" | "pending_visual_verification";
  sha256: string;
  blob: Blob;
  previewUrl: string;
  sizeBytes: number;
  sharpness: number;
  brightness: number;
  motionRatio: number;
  isAcceptable: boolean;
  issues: string[];
}

export async function computeBlobSha256(blob: Blob): Promise<string> {
  if (!globalThis.crypto?.subtle) return "";
  const buf = await blob.arrayBuffer();
  const digest = await globalThis.crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

/**
 * Evalúa brillo, nitidez por varianza del Laplaciano 2D y desenfoque direccional
 * por movimiento sobre un arreglo en escala de grises (0..255).
 */
export function analyzeGrayscaleQuality(
  gray: Float32Array,
  width: number,
  height: number
): PhotoQualityMetrics {
  const totalPixels = width * height;
  let sumB = 0;
  let clippedDark = 0;
  let clippedBright = 0;
  for (let i = 0; i < totalPixels; i++) {
    sumB += gray[i];
    if (gray[i] <= 5) clippedDark++;
    if (gray[i] >= 250) clippedBright++;
  }
  const brightness = totalPixels > 0 ? sumB / totalPixels : 0;

  let sumLap = 0;
  let sumLap2 = 0;
  let sumGx = 0;
  let sumGy = 0;
  let count = 0;
  for (let y = 1; y < height - 1; y++) {
    for (let x = 1; x < width - 1; x++) {
      const idx = y * width + x;
      const lap =
        gray[idx - width] +
        gray[idx + width] +
        gray[idx - 1] +
        gray[idx + 1] -
        4 * gray[idx];
      sumLap += lap;
      sumLap2 += lap * lap;

      const dx = gray[idx + 1] - gray[idx];
      const dy = gray[idx + width] - gray[idx];
      sumGx += dx * dx;
      sumGy += dy * dy;
      count++;
    }
  }

  const meanLap = count > 0 ? sumLap / count : 0;
  const sharpness = count > 0 ? sumLap2 / count - meanLap * meanLap : 0;
  const gx = count > 0 ? sumGx / count : 0;
  const gy = count > 0 ? sumGy / count : 0;
  const minG = Math.min(gx, gy);
  const maxG = Math.max(gx, gy);
  const motionRatio = maxG > 1e-6 ? minG / maxG : 1;

  const issues: string[] = [];
  if (Math.min(width, height) < 240 || Math.max(width, height) < 320) {
    issues.push("Resolución insuficiente; acerca el celular y repite la captura.");
  }
  const isMotionBlurred =
    motionRatio < PHOTO_MOTION_BLUR_RATIO &&
    minG < PHOTO_MOTION_MIN_AXIS_GRADIENT &&
    sharpness < PHOTO_MOTION_MAX_SHARPNESS;

  if (isMotionBlurred) {
    issues.push(`Foto movida (desenfoque por movimiento, ratio ${motionRatio.toFixed(2)})`);
  } else if (sharpness < PHOTO_MIN_SHARPNESS) {
    issues.push(`Baja nitidez (${sharpness.toFixed(1)} < ${PHOTO_MIN_SHARPNESS})`);
  }
  if (brightness < 30 || clippedDark / totalPixels >= 0.7) issues.push("Muy oscura o con zonas oscuras dominantes");
  if (brightness > 245 || clippedBright / totalPixels >= 0.7) issues.push("Sobreexpuesta o con zonas saturadas dominantes");

  return {
    sharpness: Number(sharpness.toFixed(1)),
    brightness: Number(brightness.toFixed(1)),
    motionRatio: Number(motionRatio.toFixed(2)),
    isAcceptable: issues.length === 0,
    issues,
  };
}

/** Comprime a JPEG < 150 KB y evalúa brillo, nitidez y desenfoque por movimiento en cliente. */
export async function processAndCheckPhoto(file: File, maxBytes = 153600): Promise<ClientPhotoCheck> {
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  const maxDim = 1280;
  let w = bitmap.width;
  let h = bitmap.height;
  if (w > maxDim || h > maxDim) {
    const scale = maxDim / Math.max(w, h);
    w = Math.max(1, Math.round(w * scale));
    h = Math.max(1, Math.round(h * scale));
  }

  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Canvas 2D no disponible.");
  ctx.drawImage(bitmap, 0, 0, w, h);

  // Reducir simétricamente a 640px máx. para evitar inflar nitidez por compresión de bordes borrosos.
  const qScale = Math.min(1, PHOTO_ANALYSIS_MAX_DIM / Math.max(w, h));
  const qw = Math.max(3, Math.round(w * qScale));
  const qh = Math.max(3, Math.round(h * qScale));
  const qCanvas = document.createElement("canvas");
  qCanvas.width = qw;
  qCanvas.height = qh;
  const qCtx = qCanvas.getContext("2d");
  if (!qCtx) throw new Error("Canvas de análisis no disponible.");
  qCtx.drawImage(canvas, 0, 0, qw, qh);
  const gray = new Float32Array(qw * qh);

  let blob: Blob | null = null;
  for (const qualityLevel of [0.8, 0.65, 0.5, 0.35]) {
    blob = await new Promise<Blob | null>((res) => canvas.toBlob(res, "image/jpeg", qualityLevel));
    if (blob && blob.size <= maxBytes) break;
  }
  if (!blob || blob.size > maxBytes) throw new Error("No se pudo comprimir la fotografía al límite permitido.");
  // Re-evaluar el JPEG real que enviamos; la compresión puede borrar detalle.
  const compressed = await createImageBitmap(blob);
  qCtx.clearRect(0, 0, qw, qh);
  qCtx.drawImage(compressed, 0, 0, qw, qh);
  compressed.close();
  bitmap.close();
  const actual = qCtx.getImageData(0, 0, qw, qh).data;
  for (let i = 0; i < gray.length; i++) {
    gray[i] = 0.299 * actual[i * 4] + 0.587 * actual[i * 4 + 1] + 0.114 * actual[i * 4 + 2];
  }
  const quality = analyzeGrayscaleQuality(gray, qw, qh);
  const sha256 = await computeBlobSha256(blob);

  return {
    sha256,
    blob,
    previewUrl: URL.createObjectURL(blob),
    sizeBytes: blob.size,
    sharpness: quality.sharpness,
    brightness: quality.brightness,
    motionRatio: quality.motionRatio,
    isAcceptable: quality.isAcceptable,
    issues: quality.issues,
  };
}
