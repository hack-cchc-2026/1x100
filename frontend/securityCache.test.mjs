import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";

test("only same-origin allowlisted paths can enter the shell cache", async () => {
  const origin = "https://aguila.test";
  const handlers = {};
  const writes = [];
  const requests = [];
  const cache = {
    match: async () => undefined,
    put: async (key) => writes.push(typeof key === "string" ? key : key.url),
  };
  runInNewContext(readFileSync(new URL("./public/sw.js", import.meta.url), "utf8"), {
    URL, Response,
    self: {location: {origin}, addEventListener: (name, fn) => { handlers[name] = fn; }},
    caches: {open: async () => cache},
    fetch: async req => {
      requests.push(req.url);
      return {ok: true, type: "basic", redirected: false,
        headers: new Headers({"content-type": req.url.includes("/assets/") ? "text/javascript" : "text/html"}),
        clone() { return this; }};
    },
  });
  function dispatch(path, method = "GET", mode = "navigate") {
    let pending;
    handlers.fetch({request: {url: new URL(path, origin).href, method, mode},
      respondWith(promise) {pending = promise;}});
    return pending;
  }
  for (const path of ["/docs", "/openapi.json", "/api/v1/observations", "/ws/live", "/private", "https://other.test/app"]) {
    assert.equal(dispatch(path), undefined);
    assert.equal(dispatch(path, "GET", "cors"), undefined);
  }
  assert.equal(dispatch("/app", "POST"), undefined);
  assert.equal(requests.length, 0);
  assert.equal(writes.length, 0);
  await dispatch("/app");
  await dispatch("/assets/app-hash.js", "GET", "cors");
  assert.deepEqual(writes, ["/index.html", origin + "/assets/app-hash.js"]);
});
