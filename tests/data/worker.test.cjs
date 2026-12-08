// by IQ Online Studio, github.com/iqonli/vers

const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
  const source = fs.readFileSync('tools/static_worker.js','utf8');
  const {default: worker} = await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
  let calls = 0;
  const env = {ASSETS:{async fetch(request) {
    calls++;
    return new Response(request.method === 'HEAD' ? null : 'asset', {status:404,headers:{'Content-Type':'text/plain','X-Test':'kept'}});
  }}};
  for (const method of ['GET','HEAD']) {
    const result = await worker.fetch(new Request('https://example.com/all.json',{method}),env);
    assert.equal(result.status,404);
    assert.equal(result.headers.get('Access-Control-Allow-Origin'),'*');
    assert.equal(result.headers.get('X-Test'),'kept');
    assert.equal(await result.text(),method==='HEAD'?'':'asset');
  }
  const result = await worker.fetch(new Request('https://example.com/all.json',{method:'OPTIONS'}),env);
  assert.equal(result.status,204);
  assert.equal(result.headers.get('Access-Control-Allow-Headers'),'Cache-Control, Pragma');
  assert.equal(calls,2);
  console.log('Worker GET, HEAD and OPTIONS tests passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
