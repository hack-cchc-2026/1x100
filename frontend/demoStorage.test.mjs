import test from "node:test";
import assert from "node:assert/strict";
import { demoStorageKey } from "./src/lib/demoStorage.ts";

test("una nueva demo separa sesiones, cola, rol y referencias sin borrar la anterior", () => {
  const a = {development: true, demo_data_version: "boldos-01"};
  const b = {...a, demo_data_version: "boldos-02"};
  for (const key of ["", "aguila_role_v1", "tap-v1"]) {
    const store = new Map([[key, "legacy"], [demoStorageKey(a, key), "pendiente"]]);
    assert.equal(store.get(demoStorageKey(b, key)), undefined);
    assert.equal(store.get(demoStorageKey({...a}, key)), "pendiente");
    assert.equal(store.get(key), "legacy");
  }
});

test("conserva el ámbito por actor y no cambia las claves de producción", () => {
  const id = {demo: true, demo_data_version: "demo-2"};
  const key = "site:actor:inspector";
  assert.notEqual(demoStorageKey(id, key), demoStorageKey(id, "site:actor:manager"));
  assert.equal(demoStorageKey({...id, demo: false}, key), key);
  assert.equal(demoStorageKey({development: true}, key), key);
  assert.equal(demoStorageKey({...id, demo_data_version: "a:b"}, key), key);
});
