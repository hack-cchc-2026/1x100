import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { evaluateRule, evaluateStep, measurementBlocker, normativeVerificationComplete, parseMeasure, restoreNormativeInputs, serializeInputs } from './src/lib/normativeCheck.ts';

const H01 = {
  rule_id: 'OGUC-H01', revision: 1, source_id: 'OGUC', article: '4.1.1', metodo: 'medicion',
  aplica_si: '', requisito: 'Altura piso a cielo >= 2,30 m.', evidencia_requerida: '', is_draft: true, guia: '',
  measures: [{ key: 'altura_piso_cielo_m', label: 'Altura piso a cielo', unit: 'm', comparator: 'min', limit: 2.3 }],
};
const PIN = {
  ...H01, rule_id: 'CDT-PIN-01', metodo: 'visual',
  measures: [{ key: 'defecto_largo_mm', label: 'Largo', unit: 'mm', comparator: 'max', limit: 5 }],
};
const S15 = {
  ...H01, rule_id: 'OGUC-S15',
  measures: [{ key: 'altura_mecanismo_m', label: 'Mecanismo', unit: 'm', comparator: 'target', limit: 0.95 }],
};
const val = (k, v) => ({ aplica: true, valores: { [k]: v } });

test('accepts comma or dot decimals and rejects junk', () => {
  assert.equal(parseMeasure('2,35'), 2.35);
  assert.equal(parseMeasure(' 2.3 '), 2.3);
  assert.equal(parseMeasure(''), null);
  assert.equal(parseMeasure('-1'), null);
  assert.equal(parseMeasure('abc'), null);
});

test('mirrors backend outcomes', () => {
  assert.equal(evaluateRule(H01, val('altura_piso_cielo_m', '2,30')).outcome, 'CUMPLE');
  const low = evaluateRule(H01, val('altura_piso_cielo_m', '2,25'));
  assert.equal(low.outcome, 'NO_CUMPLE');
  assert.match(low.motivo, /2,25 m < mínimo 2,3 m/);
  assert.equal(evaluateRule(H01, undefined).outcome, 'REQUIERE_REVISION');
  assert.equal(evaluateRule(PIN, val('defecto_largo_mm', '3')).outcome, 'REQUIERE_REVISION');
  assert.equal(evaluateRule(PIN, val('defecto_largo_mm', '8')).outcome, 'NO_CUMPLE');
  assert.equal(evaluateRule(S15, val('altura_mecanismo_m', '1')).outcome, 'REQUIERE_REVISION');
  assert.equal(evaluateRule(S15, val('altura_mecanismo_m', '0,95')).outcome, 'CUMPLE');
  assert.equal(evaluateRule(H01, { aplica: false, valores: {} }).outcome, 'NO_APLICA');
});

test('serializes only informed rules as numbers', () => {
  assert.equal(serializeInputs([H01, PIN], {}), '');
  assert.deepEqual(
    JSON.parse(serializeInputs([H01, PIN], {
      'OGUC-H01': val('altura_piso_cielo_m', '2,4'),
      'CDT-PIN-01': { aplica: true, valores: { defecto_largo_mm: '' } },
    })),
    { 'OGUC-H01': { aplica: true, valores: { altura_piso_cielo_m: 2.4 } } },
  );
});

test('range comparator and visual part keep human in the loop', () => {
  const A27 = { ...H01, rule_id: 'OGUC-A27',
    measures: [{ key: 'h', label: 'Altura', unit: 'm', comparator: 'range', limit: 0.4, limit_max: 0.8 }] };
  assert.equal(evaluateRule(A27, val('h', '0,8')).outcome, 'CUMPLE');
  assert.equal(evaluateRule(A27, val('h', '0,85')).outcome, 'NO_CUMPLE');
  const A21 = { ...H01, rule_id: 'OGUC-A21', parte_visual: 'superficie antideslizante',
    measures: [{ key: 'd', label: 'Diámetro', unit: 'cm', comparator: 'min', limit: 3.5 }] };
  const r = evaluateRule(A21, val('d', '6'));
  assert.equal(r.outcome, 'REQUIERE_REVISION');
  assert.match(r.motivo, /antideslizante/);
});

test('zona húmeda del baño (RIC-E01, RIC-E02, RIC-L17): sin medidas, nunca CUMPLE', () => {
  const sinMedidas = (rule_id, metodo) => ({ ...H01, rule_id, metodo, measures: [] });
  const defs = [sinMedidas('RIC-E01', 'mixta'), sinMedidas('RIC-E02', 'documental'), sinMedidas('RIC-L17', 'mixta')];
  for (const def of defs) {
    assert.equal(evaluateRule(def).outcome, 'REQUIERE_REVISION');
    assert.equal(evaluateRule(def, { aplica: true, valores: {} }).outcome, 'REQUIERE_REVISION');
    assert.equal(evaluateRule(def, { aplica: false, valores: {} }).outcome, 'NO_APLICA');
  }
  assert.match(evaluateRule(defs[1]).motivo, /documental/i);
});

test('applicable measurements must be complete and valid before conformity', () => {
  for (const value of ['', 'abc', '2.2']) {
    assert.ok(measurementBlocker([evaluateRule(H01, val('altura_piso_cielo_m', value))]));
  }
  assert.ok(measurementBlocker([evaluateRule(S15, val('altura_mecanismo_m', '0.96'))]));
  assert.equal(measurementBlocker([evaluateRule(H01, val('altura_piso_cielo_m', '2.4'))]), null);
  assert.equal(measurementBlocker([evaluateRule(H01, { aplica: false, valores: {} })]), null);
  assert.match(measurementBlocker([evaluateRule(H01, { aplica: false, valores: {} })], true), /Todas las reglas/);
  assert.equal(measurementBlocker([evaluateRule({ ...PIN, measures: [] })]), null);
});

const tramo = (k, t) => ({ aplica: true, valores: {}, tramos: { [k]: t } });

test('tramos de un toque reflejan el backend sin inventar una cifra', () => {
  assert.equal(evaluateRule(H01, tramo('altura_piso_cielo_m', 'sobre')).outcome, 'CUMPLE');
  assert.equal(evaluateRule(H01, tramo('altura_piso_cielo_m', 'bajo')).outcome, 'NO_CUMPLE');
  const medio = evaluateRule(H01, tramo('altura_piso_cielo_m', 'medio'));
  assert.equal(medio.outcome, 'REQUIERE_REVISION');
  assert.equal(medio.measures[0].value, null);
  assert.match(medio.motivo, /2,29 y 2,31/);
  assert.equal(evaluateRule(S15, tramo('altura_mecanismo_m', 'si')).measures[0].ok, true);
  assert.equal(evaluateRule(S15, tramo('altura_mecanismo_m', 'no')).measures[0].ok, null);
});

test('el tramo en el límite y el valor fijo distinto bloquean Está bien', () => {
  assert.match(measurementBlocker([evaluateRule(H01, tramo('altura_piso_cielo_m', 'medio'))]), /en el límite/);
  assert.ok(measurementBlocker([evaluateRule(S15, tramo('altura_mecanismo_m', 'no'))]));
  assert.equal(measurementBlocker([evaluateRule(H01, tramo('altura_piso_cielo_m', 'sobre'))]), null);
  assert.match(measurementBlocker([evaluateRule(H01, { aplica: true, valores: {} })]), /Falta medir/);
});

test('serializa el tramo y la cifra escrita manda', () => {
  assert.deepEqual(JSON.parse(serializeInputs([H01], { 'OGUC-H01': tramo('altura_piso_cielo_m', 'sobre') })),
    { 'OGUC-H01': { aplica: true, valores: {}, tramos: { altura_piso_cielo_m: 'sobre' } } });
  const both = { aplica: true, valores: { altura_piso_cielo_m: '2,2' }, tramos: { altura_piso_cielo_m: 'sobre' } };
  assert.deepEqual(JSON.parse(serializeInputs([H01], { 'OGUC-H01': both })),
    { 'OGUC-H01': { aplica: true, valores: { altura_piso_cielo_m: 2.2 } } });
  assert.equal(evaluateRule(H01, both).outcome, 'NO_CUMPLE');
});

test('restaura valores, tramos y aplicabilidad guardados al volver al control', () => {
  const defs = [H01, PIN, S15];
  const original = evaluateStep(defs, {
    [H01.rule_id]: val('altura_piso_cielo_m', '2,4'),
    [PIN.rule_id]: { aplica: false, valores: {} },
    [S15.rule_id]: tramo('altura_mecanismo_m', 'si'),
  });
  const restored = restoreNormativeInputs(original);
  assert.deepEqual(restored[H01.rule_id].valores, { altura_piso_cielo_m: '2.4' });
  assert.equal(restored[PIN.rule_id].aplica, false);
  assert.deepEqual(restored[S15.rule_id].valores, {});
  assert.deepEqual(restored[S15.rule_id].tramos, { altura_mecanismo_m: 'si' });
  assert.deepEqual(evaluateStep(defs, restored), original);
  assert.deepEqual(restoreNormativeInputs([]), {});
  assert.equal(normativeVerificationComplete(evaluateStep(defs, restored)), true);
});

test('solo marca Verificado un examen aplicable sin incumplimientos ni revisiones pendientes', () => {
  const completed = evaluateRule(H01, val('altura_piso_cielo_m', '2.4'));
  const excluded = evaluateRule(S15, { aplica: false, valores: {} });
  assert.equal(normativeVerificationComplete([completed, excluded]), true);
  assert.equal(normativeVerificationComplete([excluded]), false);
  assert.equal(normativeVerificationComplete([]), false);
  assert.equal(normativeVerificationComplete([completed, evaluateRule(PIN, val('defecto_largo_mm', '3'))]), false);
  assert.equal(normativeVerificationComplete([evaluateRule(H01, val('altura_piso_cielo_m', '2.2'))]), false);
});

test('el panel normativo se reinicia por instancia y respeta la apertura manual', () => {
  const workspace = readFileSync(new URL('./src/components/InspectorWorkspace.tsx', import.meta.url), 'utf8');
  const panel = readFileSync(new URL('./src/components/NormativeCheckPanel.tsx', import.meta.url), 'utf8');
  const app = readFileSync(new URL('./src/App.tsx', import.meta.url), 'utf8');
  assert.match(workspace, /<NormativeCheckPanel\s+key=\{activeCtrl\.instance_id\}/);
  assert.match(panel, /manualOpen \?\? \(!verified && !recorded && visualElements\.length > 0\)/);
  assert.match(panel, /setManualOpen\(!open\)/);
  assert.match(panel, /Verificado ✓/);
  assert.match(app, /normativeDrafts\[activeCtrl\.instance_id\] \?\? restoreNormativeInputs\(activeCtrl\.normative_checks \?\? \[\]\)/);
});
