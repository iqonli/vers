const assert = require("node:assert/strict");
const http = require("node:http");
const { VersClient, validApp } = require("../../res/javascript/vers.js");

const remote = {
  schemaVer: 1, app: "demo", name: "Demo App", verCode: 2,
  verDate: "2026-12-07", verName: "1.2-3+4_5",
  verFull: "1.10.0_2", note: "from-json"
};
const raw = JSON.stringify(remote);
const all = JSON.stringify({schemaVer:1, apps:{demo:Object.fromEntries(Object.entries(remote).filter(([k])=>k!=="schemaVer"))}});
const server = http.createServer((req,res) => {
  const routes = {
    "/bad/demo.json": '{"schemaVer":999,"app":"demo"}',
    "/bad/vers.json": '{"schemaVer":999,"apps":{}}',
    "/demo.json": raw,
    "/vers.json": all,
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
    console.log("JavaScript client: PASS");
  } finally { server.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
