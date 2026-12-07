/*
MIT License

Copyright (c) 2026 IQ Online Studio

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// by IQ Online Studio, github.com/iqonli/vers

const assert = require("node:assert/strict");
const http = require("node:http");
const { VersClient, validApp } = require("../../lib/javascript/vers.js");

const ids = require("../identifiers.json");
for (const value of ids.valid) assert.equal(validApp(value),true,value);
for (const value of ids.invalid) assert.equal(validApp(value),false,value);
const sharedSources = require("../../lib/sources.json");
const sharedClient = new VersClient({sources: sharedSources.GLOBAL});
assert.deepEqual(sharedClient.sources, sharedSources.GLOBAL);
sharedClient.setSources([]);
assert.ok(sharedSources.GLOBAL.length > 0, "client must not mutate the shared manifest");
const cases = require("../conformance.json");
const transport = require("../transport.json");
assert.equal(globalThis.Vers, undefined, "CommonJS import must not create a global");
const browser = require("node:vm").createContext({});
require("node:vm").runInContext(require("node:fs").readFileSync("lib/javascript/vers.js", "utf8"), browser);
assert.equal(typeof browser.Vers.VersClient, "function", "browser entry point");
const remote = {
  schemaVer: 1, app: "demo", name: "Demo App", verCode: 2,
  verDate: "2026-12-07", verName: "1.2-3+4_5",
  verFull: "1.10.0_2", note: "from-json"
};
const raw = JSON.stringify(remote);
const all = JSON.stringify({schemaVer:1, apps:{demo:Object.fromEntries(Object.entries(remote).filter(([k])=>k!=="schemaVer"))}});
const server = http.createServer((req,res) => {
  if (req.url.startsWith("/fields/")) {
    const value = {schemaVer:1,app:"demo",stamp:"2024-01-01T00:00:00Z"};
    if (req.url.startsWith("/fields/good/")) Object.assign(value, {"":"empty-key",flag:false,nil:null,list:[false,null,{a:1}]});
    res.end(JSON.stringify(value)); return;
  }
  if (req.url.startsWith("/slow/")) {
    setTimeout(() => res.end(raw), 100); return;
  }
  if (req.url.startsWith("/transport/")) {
    const c = transport[+req.url.split("/")[2]];
    res.writeHead(c.status); res.end(req.url.endsWith("all.json") ? c.all : c.app); return;
  }
  if (req.url.startsWith("/case/")) {
    res.end(JSON.stringify(cases[+req.url.split("/")[2]].remote)); return;
  }
  const routes = {
    "/bad/demo.json": '{"schemaVer":999,"app":"demo"}',
    "/bad/all.json": '{"schemaVer":999,"apps":{}}',
    "/demo.json": raw,
    "/all.json": all,
    "/vers.json": '{"schemaVer":1,"app":"vers","verCode":7}',
    "/demo/name.txt": "Demo App TXT\n",
    "/demo/note.txt": "plain text; not JSON\n",
    "/demo/empty.txt": ""
  };
  if (!(req.url in routes)) { res.writeHead(404); res.end("not found"); return; }
  res.writeHead(200, {"Content-Type":"application/json; charset=utf-8"});
  res.end(routes[req.url]);
});

(async () => {
  await new Promise(resolve => server.listen(8765, "127.0.0.1", resolve));
  try {
    const base = "http://127.0.0.1:8765";
    assert.equal((await new VersClient({sources:[base]}).getApp("vers")).verCode,7);
    assert.ok((await new VersClient({sources:[base]}).getAll()).apps);
    const configured = new VersClient();
    assert.equal((await configured.check({schemaVer:1,app:'demo',verCode:1})).status,'ERROR');
    const values = [base+'/bad/'];
    configured.setSources(values); values.length = 0;
    configured.addSources([base+'/']);
    assert.deepEqual(configured.sources,[base+'/bad',base]);
    assert.deepEqual(await configured.getApp('demo'),remote);
    configured.addSources([]);
    assert.equal(configured.sources.length,2);
    configured.setSources([]);
    await assert.rejects(configured.getApp('demo'),/no data sources configured/);
    assert.deepEqual(new VersClient().sources,[]);
    const client = new VersClient({sources:[base+"/bad",base],timeout:2000});
    assert.equal(validApp("demo.app_1"), true);
    for (const app of ["", ".", "..", "Demo", "demo/", "con", "com1", "name."]) assert.equal(validApp(app), false);
    assert.deepEqual(await client.getApp("demo"), remote);
    assert.equal(await client.getRawApp("demo"), raw);
    assert.equal(await client.getField("demo","note"), "from-json");
    assert.equal(await client.getFieldText("demo","note"), "plain text; not JSON\n");
    assert.equal(await client.getFieldText("demo","empty"), "");
    assert.equal((await client.getAll()).apps.demo.app, "demo");
    assert.equal((await client.getRawAll()), all);

    const check = async local => client.check(JSON.stringify(local));
    let result = await check({...remote,verCode:1,verDate:"1900-01-01",verFull:"0"});
    assert.equal(result.status,"UPDATE"); assert.equal(result.comparedBy,"verCode");
    result = await check({...remote,verCode:3});
    assert.equal(result.status,"OLDER");
    result = await check({...remote,verCode:-1,verDate:"invalid",verName:"1.2+3-4_5",verFull:"1.9.0_1"});
    assert.equal(result.status,"UPDATE"); assert.equal(result.comparedBy,"verFull");
    result = await check({...remote,verCode:-1,verDate:"2026-12-07T01:00:00+01:00"});
    assert.equal(result.status,"SAME"); assert.equal(result.comparedBy,"verDate");
    result = await check({schemaVer:1,app:"demo"});
    assert.equal(result.status,"ERROR");
    assert.equal(result.source,base);
    await assert.rejects(() => client.getApp("../demo"));
    for (const [i, c] of cases.entries()) {
      const source = base + "/case/" + i;
      const result = await new VersClient({sources:[source, base]}).check(c.local);
      assert.deepEqual([result.status, result.comparedBy], [c.status, c.field], c.name);
      assert.equal(result.source, source, c.name);
      assert.deepEqual(result.remote, c.remote, c.name);
    }
    for (const [i, c] of transport.entries()) {
      const tested = new VersClient({sources:[base+"/transport/"+i,base]});
      assert.deepEqual(await tested.getApp("demo"),remote,c.name);
      assert.equal((await tested.getAll()).apps.demo.verCode,2,c.name);
    }
    const fields = new VersClient({sources:[base+"/fields/missing",base+"/fields/good"]});
    for (const [key, value] of Object.entries({"":"empty-key",flag:false,nil:null,list:[false,null,{a:1}]})) {
      assert.deepEqual(await fields.getField("demo",key),value,key);
    }
    assert.deepEqual(await new VersClient({sources:[base+"/slow",base],timeout:30}).getApp("demo"),remote);
    await assert.rejects(new VersClient({sources:[base+"/missing",base+"/bad"]}).getApp("demo"),
      e => e.message.includes(base+"/missing") && e.message.includes(base+"/bad"));
    console.log(`JavaScript client: PASS (${cases.length} shared cases)`);
  } finally { server.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
