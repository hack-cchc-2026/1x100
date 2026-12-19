import test from 'node:test'
import assert from 'node:assert/strict'
import { fingerprint, compare, compareDistance, summarizeSpectrum } from './src/lib/tapSpectrum.ts'

function taps(rate, hz, gain = 0.6, count = 3, durationSec = 3, startSec = 0.5, spacingSec = 1) {
  const audio = new Float32Array(durationSec * rate)
  for (let hit = 0; hit < count; hit++) {
    const offset = Math.round((startSec + hit * spacingSec) * rate)
    for (let i = 0; i < rate / 2 && offset + i < audio.length; i++) {
      const t = i / rate
      const value = gain * Math.exp(-14 * t) * Math.sin(2 * Math.PI * hz * t)
      audio[offset + i] = Math.max(-1, Math.min(1, value))
    }
  }
  return audio
}

function profile(rate, hz, gain) {
  const result = fingerprint(taps(rate, hz, gain), rate)
  assert.ok(Array.isArray(result) && result.length > 1)
  assert.ok(result.every(x => Number.isFinite(x) && x >= 0 && x <= 1.000001))
  assert.ok(result.some(x => x > 0))
  return result
}

for (const rate of [44100, 48000]) {
  test(rate + ' Hz compares three impacts independently of gain', () => {
    assert.equal(compare(profile(rate, 500, 0.7), profile(rate, 500, 0.25)), 'SIMILAR')
  })

  test(rate + ' Hz distinguishes low and high impacts', () => {
    assert.equal(compare(profile(rate, 500), profile(rate, 4500)), 'DIFFERENT')
  })

  const invalid = {
    silence: () => new Float32Array(3 * rate),
    clipping: () => taps(rate, 500, 4),
    'single impact': () => taps(rate, 500, 0.6, 1),
    'continuous tone': () => new Float32Array(3 * rate).map(
      (_, i) => 0.5 * Math.sin(2 * Math.PI * 500 * i / rate)
    ),
  }
  for (const [name, capture] of Object.entries(invalid)) {
    test(rate + ' Hz rejects ' + name, () => {
      assert.equal(fingerprint(capture(), rate), null)
    })
  }
}

test('5s capture accepts 4 consistent impacts and matches 3-impact profile', () => {
  const rate = 44100
  const base = fingerprint(taps(rate, 500, 0.5, 3, 5, 0.7, 1.0), rate)
  const four = fingerprint(taps(rate, 500, 0.5, 4, 5, 0.7, 0.9), rate)
  assert.ok(base && four)
  assert.equal(compare(base, four), 'SIMILAR')
  assert.ok(compareDistance(base, four) <= 0.25)
})

test('5s capture ignores initial screen-tap click within first 250ms', () => {
  const rate = 48000
  const audio = taps(rate, 500, 0.55, 3, 5, 1.0, 1.0)
  for (let i = 0; i < Math.round(rate * 0.08); i++) {
    audio[i] = 0.5 * Math.exp(-40 * (i / rate)) * Math.sin(2 * Math.PI * 3200 * (i / rate))
  }
  const result = fingerprint(audio, rate)
  const clean = fingerprint(taps(rate, 500, 0.55, 3, 5, 1.0, 1.0), rate)
  assert.ok(result && clean)
  assert.equal(compare(clean, result), 'SIMILAR')
})

test('summarizeSpectrum reports higher lowBandRatio for low-frequency impact', () => {
  const rate = 44100
  const low = summarizeSpectrum(profile(rate, 500, 0.5))
  const high = summarizeSpectrum(profile(rate, 4500, 0.5))
  assert.ok(low.lowBandRatio > high.lowBandRatio)
  assert.ok(high.centroidHz > low.centroidHz)
  assert.ok(Number.isFinite(low.lowBandRatio) && Number.isFinite(low.centroidHz))
})
