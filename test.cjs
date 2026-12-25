const {test}=require('node:test');const assert=require('node:assert/strict');const server=require('./server.cjs');
test('HTTP room lifecycle, authenticated signaling and QR generation',async()=>{await new Promise(r=>server.listen(0,'127.0.0.1',r));const root='http://127.0.0.1:'+server.address().port;const controllers=[];const post=async(p,b)=>{const r=await fetch(root+'/api/'+p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});return {status:r.status,...await r.json()};};async function stream(p){const c=new AbortController();controllers.push(c);const r=await fetch(root+'/api/events?'+new URLSearchParams({code:p.code,token:p.token}),{signal:c.signal});assert.equal(r.status,200);return r.body.getReader();}async function wait(reader,needle){let data='';while(!data.includes(needle)){const {value,done}=await reader.read();assert.equal(done,false);data+=Buffer.from(value).toString();}return data;}try{const health=await fetch(root+'/health');assert.equal(health.status,200);assert.deepEqual(await health.json(),{ok:true});const html=await fetch(root);assert.equal(html.headers.get('x-frame-options'),'DENY');assert.match(html.headers.get('content-security-policy'),/form-action 'self'/);assert.match(await html.text(),/DeviceBridge/);assert.equal((await fetch(root+'/api/create',{method:'POST',body:'{}'})).status,400);assert.equal((await post('create',null)).status,400);const a=await post('create',{name:'Laptop'});assert.equal(a.status,200);assert.match(a.code,/^[A-Z2-9]{10}$/);const ar=await stream(a);await wait(ar,'Laptop');const b=await post('join',{code:a.code,name:'Phone'});assert.equal(b.status,200);const br=await stream(b);await wait(br,'Phone');await wait(ar,'Phone');assert.equal((await post('signal',{code:a.code,token:'wrong',to:b.id,kind:'offer',data:{}})).status,401);assert.equal((await post('signal',{code:a.code,token:a.token,to:b.id,kind:'offer',data:{}})).status,400);assert.equal((await post('signal',{code:a.code,token:a.token,to:b.id,kind:'offer',data:{type:'offer',sdp:'test'}})).status,200);assert.match(await wait(br,'event: signal'),/test/);const qr=await fetch(root+'/api/qr?invite='+encodeURIComponent(root+'/?join='+a.code));assert.equal(qr.status,200);assert.match(await qr.text(),/<svg/);assert.equal((await post('leave',b)).status,200);assert.equal((await post('leave',a)).status,200);assert.equal((await post('join',{code:a.code,name:'Other'})).status,404);}finally{for(const c of controllers)c.abort();server.closeAllConnections();await new Promise(r=>server.close(r));}});

test('ZIP writer: stored entries, checksums, safe paths and duplicate names',async()=>{
 const {makeZip,safeName}=require('./public/zip.js');
 assert.equal(safeName('../evil/../../x.txt'),'evil/x.txt');
 const data=await makeZip([{name:'../x.txt',blob:new Blob(['123456789'])},{name:'x.txt',blob:new Blob([])}]);
 const bytes=Buffer.from(await data.arrayBuffer());
 assert.equal(bytes.readUInt32LE(0),0x04034b50);
 assert.equal(bytes.readUInt32LE(14),0xcbf43926);
 assert.equal(bytes.readUInt32LE(18),9);
 assert.equal(bytes.subarray(30,35).toString(),'x.txt');
 assert.ok(bytes.includes(Buffer.from('x.txt (2)')));
 assert.equal(bytes.readUInt32LE(bytes.length-22),0x06054b50);
 assert.equal(bytes.readUInt16LE(bytes.length-12),2);
 await assert.rejects(makeZip([]),/Select/);
});

test('expired recovery does not prompt for a different recipient',()=>{
 const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'public/app.js'),'utf8');
 const fn=source.slice(source.indexOf('function recoverSend('),source.indexOf('function diskAvailable('));
 let callback, prompts=0, message='', now=0;
 const room={};const peer={id:'old'},replacement={};
 const context={session:room,Date:{now:()=>now},clearTimeout(){},failedSend(){},peers:new Map(),usable:p=>!!p,chosen:()=>replacement,confirm:()=>{prompts++;return true},notice:s=>{message=s},btn:(_,cb)=>cb};
 require('node:vm').runInNewContext(fn+';recoverSend(peer,transfer,"Disconnected")',{...context,peer,transfer:{canRecover:true,integrity:true,sent:1,remotePersist:true,a:{actions:{prepend:cb=>{callback=cb}}}}});
 now=300001;callback();
 assert.equal(prompts,0);assert.match(message,/expired/);
});


test('ZIP writer avoids case and Unicode-normalization filename collisions',async()=>{
 const {makeZip}=require('./public/zip.js');
 const data=await makeZip(['Report.txt','report.TXT','caf\u00e9.txt','cafe\u0301.txt'].map(name=>({name,blob:new Blob([])})));
 const bytes=Buffer.from(await data.arrayBuffer()),names=[];let offset=0;
 while(bytes.readUInt32LE(offset)===0x04034b50){const length=bytes.readUInt16LE(offset+26);names.push(bytes.subarray(offset+30,offset+30+length).toString());offset+=30+length;}
 assert.deepEqual(names,['Report.txt','report.TXT (2)','caf\u00e9.txt','cafe\u0301.txt (2)']);
});


test('ZIP names avoid nonportable Windows components and traversal-like trailing spaces',()=>{
 const {safeName}=require('./public/zip.js');
 assert.equal(safeName('CON.txt/NUL/notes?.txt '),'_CON.txt/_NUL/notes_.txt');
 assert.equal(safeName('.. /a./COM1.log'),'_/a/_COM1.log');
 assert.equal(safeName('good/path.txt'),'good/path.txt');
});


test('interrupted direct-to-disk receive cleans up even when writer abort fails',async()=>{
 const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'public/app.js'),'utf8');
 const fn=source.slice(source.indexOf('function abortReceive('),source.indexOf('function beginReceive('));
 for(const failure of ['throw','reject']){
  let aborts=0,deletions=0,finished=0,sent=[];
  const r={id:'file',persist:true,chunks:[new Uint8Array(4)],a:{},writer:{abort(){aborts++;if(failure==='throw')throw Error('closed');return Promise.reject(Error('closed'));}}};
  const p={receiving:r};
  const ctx={p,r,clearTimeout(){},deleteLocalRecovery(){deletions++},send(_,message){sent.push(message.type)},finish(_,reason){finished++;assert.equal(reason,'Disconnected')}};
  require('node:vm').runInNewContext(fn+';abortReceive(p,r,"Disconnected");abortReceive(p,r,"Disconnected")',ctx);
  await new Promise(resolve=>setImmediate(resolve));assert.equal(p.receiving,null);assert.equal(r.aborted,true);assert.equal(r.chunks.length,0);
  assert.equal(aborts,1);assert.equal(deletions,1);assert.equal(finished,1);assert.deepEqual(sent,['cancel']);
 }
});


test('direct-to-disk cancellation and peer disconnect abort writers exactly once',async()=>{
 const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'public/app.js'),'utf8');
 const abortFn=source.slice(source.indexOf('function abortReceive('),source.indexOf('function beginReceive('));
 const failFn=source.slice(source.indexOf('function fail('),source.indexOf('async function stream('));
 const vm=require('node:vm');
 for(const mode of ['cancel','disconnect']){
  let aborts=0,finishes=[],deletes=0;
  const r={id:'disk',persist:false,chunks:[new Uint8Array([1,2])],writer:{abort(){aborts++;return Promise.resolve();}},a:{}};
  const p={receiving:r,sending:null};
  const context={p,r,watch:null,screen:null,clearTimeout(){},deleteLocalRecovery(){deletes++},
   send(){throw Error('disconnect cleanup must not signal a dead peer');},finish(_,reason){finishes.push(reason);},
   stopWatch(){},stopScreen(){},recoverSend(){},keepCheckpoint:()=>false,updateButtons(){}};
  vm.runInNewContext(abortFn+';'+failFn+(mode==='cancel'?';abortReceive(p,r,"Cancelled")':';fail(p,"Peer disconnected")'),context);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(p.receiving,null);
  assert.equal(r.aborted,true);
  assert.equal(r.chunks.length,0);
  assert.equal(aborts,1);
  assert.equal(finishes.length,1);
  assert.match(finishes[0],mode==='cancel'?/Cancelled/:/Peer disconnected/);
 }
});

test('failed disk writer close sends no delivery receipt and a fresh retry can complete',async()=>{
 const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'public/app.js'),'utf8');
 const abortFn=source.slice(source.indexOf('function abortReceive('),source.indexOf('function beginReceive('));
 const endStart=source.indexOf("if(m.type==='end'");
 const endEnd=source.indexOf("\nif(m.type==='ack'",endStart);
 assert.ok(endStart>=0&&endEnd>endStart,'disk finalization handler exists');
 const endBlock=source.slice(endStart,endEnd);
 const vm=require('node:vm');
 async function run(closeFails){
  const events=[];let aborts=0,successes=0,failures=0;
  const r={id:'disk',size:4,bytes:4,written:4,integrity:false,aborted:false,accepted:true,
   writer:{close(){events.push('close');return closeFails?Promise.reject(Error('disk full')):Promise.resolve();},
    abort(){aborts++;return Promise.resolve();}},writeChain:Promise.resolve(),a:{actions:{},status:{}}};
  const p={receiving:r};
  const context={m:{type:'end',id:'disk'},r,p,t:null,clearTimeout(){},crcHex:()=>'',
   finish(_,message){if(String(message).startsWith('Unable'))failures++;else successes++;events.push('finish:'+message);},
   progress(){},recordFile(){},fmt:()=> '4 B',send(_,message){events.push(message.type);},
  };
  await vm.runInNewContext(abortFn+';async function handleEnd(){'+endBlock+'};handleEnd()',context);
  await new Promise(resolve=>setImmediate(resolve));
  return {p,r,events,aborts,successes,failures};
 }
 const failed=await run(true);
 assert.equal(failed.p.receiving,null);
 assert.equal(failed.aborts,1);
 assert.equal(failed.successes,0);
 assert.equal(failed.failures,1);
 assert.equal(failed.events.includes('ack'),false);

 const retry=await run(false);
 assert.equal(retry.p.receiving,null);
 assert.equal(retry.aborts,0);
 assert.equal(retry.successes,1);
 assert.equal(retry.events.filter(x=>x==='ack').length,1);
});


test('receive cancellation waits for queued disk writes before releasing storage',async()=>{
 const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'public/app.js'),'utf8');
 const fn=source.slice(source.indexOf('function abortReceive('),source.indexOf('function beginReceive('));
 const vm=require('node:vm');
 for(const kind of ['writer','stage']){
  let releaseWrite,aborts=0,discards=0,finishes=0;
  const pending=new Promise(resolve=>{releaseWrite=resolve;});
  const r={id:'pending',persist:false,chunks:[],writeChain:pending,a:{},
   writer:kind==='writer'?{abort(){aborts++;return Promise.resolve();}}:null,
   stage:kind==='stage'?{}:null,
   stageApi:kind==='stage'?{discard(){discards++;return Promise.resolve();}}:null};
  const p={receiving:r};
  const context={p,r,clearTimeout(){},deleteLocalRecovery(){},send(){},finish(){finishes++;}};
  vm.runInNewContext(fn+';abortReceive(p,r,"Cancelled")',context);
  assert.equal(p.receiving,null);
  assert.equal(r.aborted,true);
  assert.equal(finishes,1);
  assert.equal(aborts,0);
  assert.equal(discards,0);
  releaseWrite();
  await pending;
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(aborts,kind==='writer'?1:0);
  assert.equal(discards,kind==='stage'?1:0);
 }
});


test('staged disk receive acknowledges only after destination publication completes',async()=>{
 const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'public/app.js'),'utf8');
 const handler=source.slice(source.indexOf("if(m.type==='end'"),source.indexOf("if(m.type==='ack'"));
 let releaseWrites,releasePublish,flushes=0,publishes=0,acks=0,finished=0;
 const writes=new Promise(resolve=>{releaseWrites=resolve;});
 const published=new Promise(resolve=>{releasePublish=resolve;});
 const r={id:'stage-end',accepted:true,bytes:4,size:4,integrity:false,written:4,
  writeChain:writes,stage:{},stageApi:{
   async flush(){flushes++;},
   async publish(){publishes++;await published;}
  },a:{}};
 const p={receiving:r};
 const context={m:{type:'end',id:r.id},r,p,clearTimeout(){},
  abortReceive(_peer,_receive,reason){throw Error('unexpected receive abort: '+reason);},
  fmt(bytes){return `${bytes} B`;},
  finish(){finished++;},progress(){},recordFile(){},
  send(_,message){if(message.type==='ack')acks++;}};
 const completion=require('node:vm').runInNewContext('(async()=>{'+handler+'})()',context);
 await completion;
 assert.equal(acks,0);
 releaseWrites();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(flushes,1);
 assert.equal(publishes,1);
 assert.equal(acks,0,'do not acknowledge before the destination is committed');
 assert.equal(p.receiving,r);
 releasePublish();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(acks,1);
 assert.equal(finished,1);
 assert.equal(p.receiving,null);
});
