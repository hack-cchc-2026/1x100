import test from "node:test";
import assert from "node:assert/strict";
import { visitControl, nextUnvisited } from "./src/lib/visit.ts";

const room = (id, state) => ({instance_id: id, control_state: state, is_applicable: true});

test("el dormitorio único termina el recorrido y se retoma solo por selección explícita", () => {
  for (const state of ["DEFERRED", "INCOMPLETE", "OBSERVED", "CONFORMANT"]) {
    const controls = [room("d1", state)];
    assert.equal(visitControl(controls, null), null);
    assert.equal(visitControl(controls, "d1"), controls[0]);
    assert.equal(nextUnvisited(controls), null);
  }
});

test("avanza por instancia sin volver a los pendientes al sincronizar", () => {
  const controls = [room("d1","INCOMPLETE"), room("d2","PENDING"), room("living","PENDING")];
  assert.equal(visitControl(controls, null), controls[1]);
  assert.equal(nextUnvisited(controls, "d2"), controls[2]);
  controls[1].control_state = "DEFERRED";
  assert.equal(visitControl(controls, null), controls[2]);
  controls[2].control_state = "INCOMPLETE";
  assert.equal(visitControl(controls, null), null);
  controls[2].control_state = "CONFORMANT";
  assert.equal(visitControl(controls, null), null);
});
