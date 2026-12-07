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
