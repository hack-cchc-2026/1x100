import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";

test("precarga la importación diferida del lector y el worker con Vary: Origin", async () => {
  const origin = "https://aguila.test";
  const handlers = {};
  const files = new Set();
  const html = '<meta data-offline-src="/assets/plan.js"><meta data-offline-src="/assets/pdf.worker.mjs">';
  runInNewContext(readFileSync(new URL("./public/sw.js", import.meta.url),"utf8"), {
    self: {location:{origin}, skipWaiting(){}, addEventListener(name,fn){handlers[name] = fn;}},
    URL, Request,
    caches:{
      open:async()=>({addAll:async urls=>urls.forEach(url=>files.add(url)),
        match:async(req,options)=> typeof req === "string" ? new Response(html) :
          files.has(new URL(req.url).pathname) && options?.ignoreVary && "local"})
    },
    fetch:async()=>{throw new Error("sin conexión");}
  });
  let pending;
  handlers.install({waitUntil(task){pending=task;}});
  await pending;
  for (const resource of ["plan.js","pdf.worker.mjs"]) {
    let reply;
    handlers.fetch({request:new Request(origin+"/assets/"+resource),respondWith(task){reply=task;}});
    assert.equal(await reply,"local");
  }
});
