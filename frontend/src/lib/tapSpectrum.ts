// Perfil experimental de impactos. La distancia espectral no certifica adherencia.
const N = 2048;
const edges = [150, 300, 600, 1000, 1500, 2200, 3200, 4400, 6000, 8000, 11000, 15000, 19000];
const BAND_MIDPOINTS = edges.slice(1).map((edge, i) => (edges[i] + edge) / 2);

function spectrum(audio: Float32Array, offset: number, rate: number) {
  const re = new Float64Array(N);
  const im = new Float64Array(N);
  // FFT radix 2 con ventana de Hann y entrada en orden de bits invertido.
  for (let i = 0, j = 0; i < N; i++) {
    re[j] = audio[offset + i] * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / (N - 1)));
    let bit = N >> 1;
    while (j & bit) { j ^= bit; bit >>= 1; }
    j ^= bit;
  }
  for (let length = 2; length <= N; length *= 2) {
    const half = length / 2;
    for (let k = 0; k < half; k++) {
      const angle = -2 * Math.PI * k / length;
      const c = Math.cos(angle), s = Math.sin(angle);
      for (let i = k; i < N; i += length) {
        const j = i + half;
        const real = c * re[j] - s * im[j];
        const imag = s * re[j] + c * im[j];
        re[j] = re[i] - real;
        im[j] = im[i] - imag;
        re[i] += real;
        im[i] += imag;
      }
    }
  }
  const bands = edges.slice(1).map(() => 0);
  for (let k = 1; k < N / 2; k++) {
    const hz = k * rate / N;
    const b = edges.findIndex(edge => hz < edge) - 1;
    if (b >= 0) bands[b] += re[k] ** 2 + im[k] ** 2;
  }
  const sum = bands.reduce((a, b) => a + b, 0);
  return sum > 1e-6 ? bands.map(v => v / sum) : null;
}

function meanProfile(profiles: number[][]): number[] {
  return profiles[0].map((_, i) => profiles.reduce((a, p) => a + p[i], 0) / profiles.length);
}

/** Distancia de variacion total (0..1) entre dos perfiles espectrales normalizados. */
export function compareDistance(reference: number[], sample: number[]): number {
  return reference.reduce((d, v, i) => d + Math.abs(v - sample[i]), 0) / 2;
}

/** Resume energia bajo 1000 Hz y centroide aproximado para contexto tecnico DSP. */
export function summarizeSpectrum(profile: number[]): { lowBandRatio: number; centroidHz: number } {
  const total = profile.reduce((a, v) => a + v, 0);
  if (total <= 1e-9) return { lowBandRatio: 0, centroidHz: 0 };
  const lowBandRatio = (profile[0] + profile[1] + profile[2]) / total;
  const centroidHz = profile.reduce((acc, v, i) => acc + v * (BAND_MIDPOINTS[i] ?? 0), 0) / total;
  return {
    lowBandRatio: Number(lowBandRatio.toFixed(3)),
    centroidHz: Number(centroidHz.toFixed(1)),
  };
}

export function fingerprint(audio: Float32Array, rate: number): number[] | null {
  if (!Number.isFinite(rate) || rate < 16000 || audio.length < rate) return null;
  const frame = Math.round(rate * 0.01);
  const levels: number[] = [];
  for (let i = 0; i + frame <= audio.length; i += frame) {
    let sum = 0;
    for (let j = i; j < i + frame; j++) {
      if (!Number.isFinite(audio[j]) || Math.abs(audio[j]) >= 0.999) return null;
      sum += audio[j] ** 2;
    }
    levels.push(Math.sqrt(sum / frame));
  }
  const sorted = [...levels].sort((a, b) => a - b);
  const gate = Math.max(0.009, sorted[Math.floor(sorted.length / 2)] * 4, sorted[sorted.length - 1] * 0.15);
  // En capturas >= 4 s descartar los primeros 250 ms para ignorar el toque en pantalla.
  const startFrame = audio.length >= rate * 4 ? Math.max(1, Math.round(0.25 / 0.01)) : 1;
  const profiles: number[][] = [];
  for (let i = startFrame; i < levels.length; i++) {
    if (levels[i] < gate || levels[i - 1] >= gate) continue;
    const start = Math.max(0, Math.floor(i * frame - N / 3));
    if (start + N > audio.length) break;
    const profile = spectrum(audio, start, rate);
    if (!profile) return null;
    profiles.push(profile);
    i += 24;
  }
  if (profiles.length < 3 || profiles.length > 6) return null;
  if (profiles.length === 3) {
    const mean = meanProfile(profiles);
    if (profiles.some(p => compare(mean, p) === "DIFFERENT")) return null;
    return mean;
  }

  let bestMean: number[] | null = null;
  let bestMaxDist = Infinity;
  for (let a = 0; a < profiles.length - 2; a++) {
    for (let b = a + 1; b < profiles.length - 1; b++) {
      for (let c = b + 1; c < profiles.length; c++) {
        const subset = [profiles[a], profiles[b], profiles[c]];
        const mean = meanProfile(subset);
        const maxDist = Math.max(...subset.map(p => compareDistance(mean, p)));
        if (maxDist < bestMaxDist) {
          bestMaxDist = maxDist;
          bestMean = mean;
        }
      }
    }
  }
  if (!bestMean || bestMaxDist > 0.25) return null;
  return bestMean;
}

export function compare(reference: number[], sample: number[]) {
  // Distancia de variacion total. Umbral piloto pendiente de calibracion fisica.
  return compareDistance(reference, sample) <= 0.25 ? "SIMILAR" : "DIFFERENT";
}
