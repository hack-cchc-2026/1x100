import test from 'node:test';
import assert from 'node:assert/strict';
import { BEDROOM_STEP, bedroomGuideElements, confirmNoEscape, reviewElements, splitBedroomRules } from './src/lib/bedroomVisualGuide.ts';

const defs = ['OGUC-H01', 'CDT-PIN-01', 'OGUC-S13', 'OGUC-S14', 'OGUC-S15', 'OGUC-S16', 'OGUC-S17'].map(rule_id => ({ rule_id }));
const photo = visibleElements => ({ isAcceptable: true, visibleElements });

test('only MATCH reviews provide allowlisted guidance', () => {
  assert.deepEqual(reviewElements({ verdict: 'MATCH', visible_elements: ['PAINT', 'PAINT', 'WINDOW', 'other'] }), ['PAINT', 'WINDOW']);
  assert.deepEqual(reviewElements({ verdict: 'UNCERTAIN', visible_elements: ['PAINT'] }), []);
  assert.deepEqual(reviewElements(null), []);
});

test('multiple photos combine visible elements and missing classifications restore all checks', () => {
  assert.deepEqual(bedroomGuideElements(BEDROOM_STEP, [photo(['PAINT']), photo(['DOOR'])]), ['PAINT', 'DOOR']);
  assert.deepEqual(bedroomGuideElements(BEDROOM_STEP, [photo(['PAINT']), photo([])]), []);
  assert.deepEqual(bedroomGuideElements(BEDROOM_STEP, [{ ...photo(['PAINT']), reviewPending: true }]), []);
  assert.deepEqual(bedroomGuideElements('CERAMICA_ADHERENCIA', [photo(['PAINT'])]), []);
});

test('painting guides paint rules without dropping height or escape rules', () => {
  const { focused, remaining } = splitBedroomRules(defs, ['PAINT']);
  assert.deepEqual(focused.map(rule => rule.rule_id), ['CDT-PIN-01']);
  assert.equal(remaining.length, 6);
  assert.equal(remaining[0].rule_id, 'OGUC-H01');
  assert.equal(splitBedroomRules(defs, ['WINDOW']).remaining.length, 7);
  assert.equal(splitBedroomRules(defs, ['DOOR']).focused.length, 5);
});

test('explicit confirmation changes only escape applicability and preserves inspector inputs', () => {
  const inputs = { 'CDT-PIN-01': { aplica: true, valores: { defecto_largo_mm: '0' } } };
  const next = confirmNoEscape(defs, inputs);
  assert.equal(Object.keys(inputs).length, 1);
  assert.equal(next['OGUC-H01'], undefined);
  assert.equal(next['CDT-PIN-01'], inputs['CDT-PIN-01']);
  for (const def of defs.slice(2)) assert.equal(next[def.rule_id].aplica, false);
});
