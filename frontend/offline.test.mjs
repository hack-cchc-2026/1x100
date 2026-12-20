import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

test("first install caches compiled scripts and CSS before activation", async () => {
  const files = new Set();
  const handlers = {};
  const html = '<script src="/assets/version.js"></script><link href="/assets/skin.css">';
  const cache = {
    addAll: async urls => urls.forEach(url => {
      if (typeof url !== "string") assert.equal(url.cache, "reload");
      files.add(typeof url === "string" ? url : new URL(url.url).pathname);
    }),
    match: async () => new Response(html)
  };
  runInNewContext(readFileSync(new URL("./public/sw.js", import.meta.url), "utf8"), {
    URL, Request,
    caches: { open: async () => cache },
    self: {
      location: {origin: "https://aguila.test"},
      addEventListener: (event, handler) => { handlers[event] = handler; },
      skipWaiting: () => { assert.ok(files.has("/assets/version.js") && files.has("/assets/skin.css")); }
    }
  });
  let done;
  handlers.install({waitUntil: task => {done = task;}});
  await done;
  assert.ok(files.has("/index.html"));
});
