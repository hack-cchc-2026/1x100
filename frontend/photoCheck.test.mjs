import test from 'node:test'
import assert from 'node:assert/strict'
import { analyzeGrayscaleQuality } from './src/lib/photoCheck.ts'
import { formatPhotoIssues } from './src/lib/labels.ts'

function createTileGrid(width, height) {
  const gray = new Float32Array(width * height)
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const isGrout = x % 20 === 0 || y % 20 === 0
      const subtleTexture = ((x * 13 + y * 17) % 11) - 5
      gray[y * width + x] = isGrout ? 95 : 175 + subtleTexture
    }
  }
  return gray
}

test('accepts sharp synthetic tile grid with isotropic gradients', () => {
  const res = analyzeGrayscaleQuality(createTileGrid(320, 240), 320, 240)
  assert.equal(res.isAcceptable, true)
  assert.equal(res.issues.length, 0)
  assert.ok(res.sharpness >= 60, `expected sharpness >= 60, got ${res.sharpness}`)
  assert.ok(res.motionRatio > 0.5, `expected motionRatio > 0.5, got ${res.motionRatio}`)
})

test('rejects uniform out-of-focus gradient frame for low sharpness', () => {
  const width = 160
  const height = 120
  const gray = new Float32Array(width * height)
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      gray[y * width + x] = 110 + (x / width) * 35 + (y / height) * 25
    }
  }
  const res = analyzeGrayscaleQuality(gray, width, height)
  assert.equal(res.isAcceptable, false)
  assert.ok(res.issues.some((msg) => msg.includes('Baja nitidez')))
})

test('rejects horizontally motion-blurred frame and formats clear hint', () => {
  const width = 160
  const height = 120
  const gray = new Float32Array(width * height)
  for (let y = 0; y < height; y++) {
    // Suave en eje horizontal (gx bajo) con contraste vertical moderado (gy > 25, nitidez < 160).
    const verticalWave = 125 + 48 * Math.sin((y / height) * Math.PI * 10)
    for (let x = 0; x < width; x++) {
      const horizontalDrift = 4 * Math.sin((x / width) * Math.PI * 2)
      gray[y * width + x] = verticalWave + horizontalDrift
    }
  }
  const res = analyzeGrayscaleQuality(gray, width, height)
  assert.equal(res.isAcceptable, false)
  assert.ok(res.motionRatio < 0.25, `expected motionRatio < 0.25, got ${res.motionRatio}`)
  assert.ok(res.sharpness < 160, `expected sharpness < 160, got ${res.sharpness}`)
  assert.ok(res.issues.some((msg) => msg.includes('Foto movida')))
  assert.ok(formatPhotoIssues(res.issues).includes('Foto movida'))
})

test('rejects dark and overexposed frames', () => {
  const dark = new Float32Array(120 * 90).fill(18)
  const darkRes = analyzeGrayscaleQuality(dark, 120, 90)
  assert.equal(darkRes.isAcceptable, false)
  assert.ok(darkRes.issues.some((msg) => msg.includes('Muy oscura')))

  const bright = new Float32Array(120 * 90).fill(250)
  const brightRes = analyzeGrayscaleQuality(bright, 120, 90)
  assert.equal(brightRes.isAcceptable, false)
  assert.ok(brightRes.issues.some((msg) => msg.includes('Sobreexpuesta')))
})

test('accepts sharp high-contrast single-axis architectural detail', () => {
  const width = 320
  const height = 240
  const gray = new Float32Array(width * height)
  for (let y = 0; y < height; y++) {
    const val = y % 12 < 6 ? 195 : 85
    for (let x = 0; x < width; x++) {
      gray[y * width + x] = val
    }
  }
  const res = analyzeGrayscaleQuality(gray, width, height)
  assert.ok(res.sharpness >= 160, `expected sharpness >= 160, got ${res.sharpness}`)
  assert.equal(res.isAcceptable, true)
  assert.equal(res.issues.length, 0)
})


test('rejects tiny sharp images: detail cannot be established', () => {
  const res = analyzeGrayscaleQuality(createTileGrid(160, 120), 160, 120)
  assert.equal(res.isAcceptable, false)
  assert.ok(res.issues.some(msg => msg.includes('Resolución insuficiente')))
})
