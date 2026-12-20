import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { getVisualGuideForItem, visualGuides } from "./src/constants/visualGuides.ts";

test("each actual inspection protocol step has a relevant visual reference", () => {
  const expected = {
    CERAMICA_ADHERENCIA: "ceramica",
    CERAMICA_MURO_COCINA: "ceramica",
    SELLO_SILICONA_TINA: "silicona",
    PENDIENTE_DESAGUE: "pendiente",
    CUBIERTA_Y_SELLO_LAVAPLATOS: "silicona",
    DIFERENCIAL_Y_ROTULACION: "electrico",
    PUERTAS_VENTANAS_Y_PINTURA: "pintura",
  };
  const yaml = readFileSync(new URL("../config/inspection_protocols.yaml", import.meta.url), "utf8");
  const realSteps = Array.from(yaml.matchAll(/step_code:\s*"([^"]+)"/g), match => match[1]);
  for (const [step_code, id] of Object.entries(expected)) {
    assert.ok(realSteps.includes(step_code));
    assert.equal(getVisualGuideForItem({step_code}).id, id);
  }
});

test("all seven categories have a deterministic mapping and complete reference metadata", () => {
  const cases = {
    CERAMICA_PISO: "ceramica",
    SILICONA_RECEPTACULO: "silicona",
    PENDIENTE_TERRAZA: "pendiente",
    APLOMO_MUROS: "aplomo",
    PINTURA_CIELO: "pintura",
    SIFON_LAVAMANOS: "sanitario",
    ENCHUFE_TIPO_L: "electrico",
  };
  for (const [step_code, id] of Object.entries(cases)) {
    const guide = getVisualGuideForItem({step_code});
    assert.equal(guide.id, id);
    assert.equal(guide.image, `/guides/${id}.jpeg`);
    assert.ok(guide.title && guide.focus && guide.checklistHint && guide.alt);
    const jpeg = readFileSync(new URL(`./public${guide.image}`, import.meta.url));
    assert.deepEqual([...jpeg.subarray(0, 3)], [0xff, 0xd8, 0xff]);
  }
});

test("sanitary and electrical guides restrict inspection to passive external observation", () => {
  const sanitary = getVisualGuideForItem({step_code:"RIDAA-R03"});
  assert.match(sanitary.safetyNote, /RIDAA-R03.*Solo inspección visual pasiva.*No presurizar/);
  for (const item of [{step_code:"RIC-E04"}, {step_code:"RIC-E07"}, {step_code:"DIFERENCIAL_Y_ROTULACION"}, {step_code:"OTRO",specialty:"ELECTRICIDAD"}]) {
    const guide = getVisualGuideForItem(item);
    assert.equal(guide.id, "electrico");
    assert.match(guide.safetyNote, /RIC-E04\/E07.*Solo inspección externa.*No abrir tableros ni cajas energizadas/);
  }
  assert.match(getVisualGuideForItem({step_code:"DIFERENCIAL_Y_ROTULACION"}).focus, /exterior del tablero/i);
});

test("unknown or absent controls degrade to null independently of the inspection flow", () => {
  for (const item of [null, undefined, {step_code:""}, {step_code:"OTRO",specialty:"TERMINACIONES_GENERALES"}, {step_code:"__proto__"}]) {
    assert.equal(getVisualGuideForItem(item), null);
  }
});

function serviceWorkerHarness(missingPath) {
  const origin = "https://aguila.test";
  const handlers = {};
  const cached = new Map();
  let networkCalls = 0;
  let offline = false;
  let installed = false;
  const cache = {
    addAll: async paths => { for (const path of paths) cached.set(typeof path === "string" ? path : new URL(path.url).pathname, new Response("shell")); },
    match: async path => cached.get(path)?.clone(),
    put: async (path, response) => { cached.set(path, response); },
  };
  runInNewContext(readFileSync(new URL("./public/sw.js", import.meta.url), "utf8"), {
    URL, Response, Request,
    self: {location:{origin}, addEventListener(name, handler){handlers[name] = handler;}, skipWaiting(){installed = true;}},
    caches: {open: async () => cache},
    fetch: async path => {
      networkCalls++;
      if (offline) throw new Error("modo avión");
      if (path === missingPath) return new Response("<html>SPA fallback</html>", {headers:{"Content-Type":"text/html"}});
      return new Response("jpeg", {headers:{"Content-Type":"image/jpeg"}});
    },
  });
  return {
    async install() {
      let pending;
      handlers.install({waitUntil(task){pending = task;}});
      await pending;
      assert.equal(installed, true);
    },
    async request(path) {
      let pending;
      handlers.fetch({request:new Request(origin + path), respondWith(task){pending = task;}});
      return pending;
    },
    disconnect() {offline = true;},
    cached,
    networkCalls: () => networkCalls,
  };
}

test("all seven guides are precached before activation and served without network in airplane mode", async () => {
  const sw = serviceWorkerHarness();
  await sw.install();
  const count = sw.networkCalls();
  assert.equal(count, 7);
  sw.disconnect();
  for (const {image} of Object.values(visualGuides)) {
    assert.ok(sw.cached.has(image));
    assert.equal(await (await sw.request(image)).text(), "jpeg");
  }
  assert.equal(sw.networkCalls(), count);
});

test("a missing guide does not prevent installation or poison the cache with SPA HTML", async () => {
  const path = visualGuides.sanitario.image;
  const sw = serviceWorkerHarness(path);
  await sw.install();
  assert.ok(sw.cached.has("/index.html"));
  assert.equal(sw.cached.has(path), false);
  assert.ok(sw.cached.has(visualGuides.electrico.image));
  sw.disconnect();
  const response = await sw.request(path);
  assert.equal(response.status, 404);
});
