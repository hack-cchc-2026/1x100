import test from 'node:test';
import assert from 'node:assert/strict';
import { orderOps, hasPendingOps, failureState, isReviewState, enqueueOp, listOps } from './src/lib/idb.ts';

const op = (id, seq, state = 'PENDING', session_id = 's1') => ({
  op_id: id, seq, sync_state: state, session_id,
  captured_at_local: id === 'a' ? '2026-12-19T11:00:00Z' : '2026-12-19T10:00:00Z',
  kind: 'EVALUATE_CONTROL', payload: {}, photo_blob: new Blob(['photo']),
});

test('operation sequence survives a backwards device clock and preserves report order', () => {
  const first = op('a', 1);
  const report = {...op('b', 2), kind:'CREATE_REPORT'};
  const last = op('c', 3);
  assert.deepEqual(orderOps([last, report, first]).map(row => row.op_id), ['a','b','c']);
});

test('all unconfirmed states block server snapshot replacement, including dead letters', () => {
  for (const state of ['PENDING','SYNCING','RETRY_WAIT','AUTH_REQUIRED','NEEDS_REVIEW','CONFLICT','DEAD_LETTER']) {
    assert.equal(hasPendingOps([op('a', 1, state)], 's1'), true);
  }
  assert.equal(hasPendingOps([op('a', 1, 'CONFIRMED'), op('b', 1, 'PENDING', 's2')], 's1'), false);
});

test('network and rate limits do not consume attempts; operation errors stop after three', () => {
  assert.deepEqual(failureState(undefined, 2, 0), {sync_state:'RETRY_WAIT', attempts:2, retry_at:5000});
  assert.deepEqual(failureState(429, 2, 0), {sync_state:'RETRY_WAIT', attempts:2, retry_at:5000});
  assert.equal(failureState(503, 0, 0).sync_state, 'RETRY_WAIT');
  assert.equal(failureState(500, 1, 0).retry_at, 10000);
  assert.deepEqual(failureState(500, 2, 0), {sync_state:'DEAD_LETTER', attempts:3});
  for (const [status, state] of [[401,'AUTH_REQUIRED'],[403,'NEEDS_REVIEW'],[422,'NEEDS_REVIEW'],[409,'CONFLICT']]) {
    assert.equal(failureState(status, 0).sync_state, state);
    assert.ok(isReviewState(state));
  }
});

test('enqueue writes snapshot and operation into the same readwrite transaction', async () => {
  const saved = [];
  const tx = {
    objectStore(name) {
      if (name === 'sessions') return {put: snapshot => saved.push(['snapshot', snapshot])};
      return {
        getAll() { const req = {result:[op('a', 4)]}; queueMicrotask(() => req.onsuccess()); return req; },
        add: row => { saved.push(['op', row]); queueMicrotask(() => tx.oncomplete()); },
      };
    },
  };
  const db = {transaction(names, mode) { assert.deepEqual(names, ['sessions','outbox']); assert.equal(mode,'readwrite'); return tx; }, close() {}};
  globalThis.indexedDB = {open() { const req = {result:db}; queueMicrotask(() => req.onsuccess()); return req; }};
  const snapshot = {session:{session_id:'s1'}};
  await enqueueOp(op('b', undefined), snapshot);
  assert.equal(saved[0][1].seq, 5);
  assert.ok(saved[0][1].photo_blob instanceof Blob);
  assert.deepEqual(saved[1], ['snapshot', snapshot]);
});

test('listOps rejects an IndexedDB read failure rather than reporting an empty queue', async () => {
  const error = new Error('disk');
  const db = {
    transaction() {
      return {objectStore() {
        return {getAll() {
          const req = {error};
          queueMicrotask(() => req.onerror());
          return req;
        }};
      }};
    },
    close() {},
  };
  globalThis.indexedDB = {open() { const req = {result:db}; queueMicrotask(() => req.onsuccess()); return req; }};
  await assert.rejects(listOps(), /disk/);
});
