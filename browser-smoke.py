from playwright.sync_api import sync_playwright,expect
import subprocess, time, os
from pathlib import Path
p=subprocess.Popen(['node','server.cjs'],env={**os.environ,'ICE_SERVERS':'[]','PORT':'3418'})
try:
 time.sleep(.4)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(args=['--no-sandbox'])
  a=browser.new_page(); b=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
  for x in [a,b]:
   x.on('pageerror',lambda e:print('PAGE ERROR',e))
   x.goto('http://localhost:3418')
  staging_result=a.evaluate("""async () => {
   const api=await DeviceBridgeStaging.createAPI();
   let failMetadata=false,failOpenWriter=false;const testEnv={navigator:globalThis.navigator,indexedDB:globalThis.indexedDB};testEnv.__stagingTestHooks={beforeSave:()=>{if(failMetadata)throw Error('synthetic IndexedDB failure');},beforeOpenWriter:()=>{if(failOpenWriter)throw Error('synthetic OPFS writer-open failure');}};
   const faultApi=await DeviceBridgeStaging.createAPI(testEnv),root=await navigator.storage.getDirectory(),stagingDir=await root.getDirectoryHandle('devicebridge-staging-v1',{create:true});
   const quotaEnv={navigator:{storage:{estimate:async()=>({quota:1024*1024,usage:900*1024}),getDirectory:()=>navigator.storage.getDirectory()}},indexedDB:globalThis.indexedDB};
   const quotaApi=await DeviceBridgeStaging.createAPI(quotaEnv),quotaId='8123456789abcdef01234567';let quotaRejected=false;
   try{await quotaApi.create({id:quotaId,peer:'peer-original',room:'room-test',name:'quota-failure.bin',size:256*1024});}catch(error){quotaRejected=/Not enough estimated browser storage/.test(error.message);}
   if(!quotaRejected||(await quotaApi.list()).some(row=>row.id===quotaId))throw Error('insufficient storage was not rejected before checkpoint creation');
   const openFailureId='6123456789abcdef01234567';failOpenWriter=true;let openFailed=false;
   try{await faultApi.create({id:openFailureId,peer:'peer-original',room:'room-test',name:'writer-open-failure.bin',size:65536});}catch{openFailed=true;}failOpenWriter=false;
   if(!openFailed||(await faultApi.list()).some(x=>x.id===openFailureId))throw Error('writer-open failure left a checkpoint');
   try{await stagingDir.getFileHandle(openFailureId+'.part');throw Error('writer-open failure left an OPFS partial');}catch(e){if(e.message==='writer-open failure left an OPFS partial')throw e;}
   let failWrite=false;const writeEnv={navigator:globalThis.navigator,indexedDB:globalThis.indexedDB};writeEnv.__stagingTestHooks={beforeWrite:()=>{if(failWrite)throw Error('synthetic OPFS write failure');}};
   const writeApi=await DeviceBridgeStaging.createAPI(writeEnv),writeFailureId='4123456789abcdef01234567';
   const writeStage=await writeApi.create({id:writeFailureId,peer:'peer-original',room:'room-test',name:'write-failure.bin',size:65536});
   failWrite=true;let writeFailed=false;try{await writeApi.append(writeStage,new Uint8Array(65536));}catch{writeFailed=true;}failWrite=false;
   if(!writeFailed||!writeStage.closed||(await writeApi.list()).some(x=>x.id===writeFailureId))throw Error('OPFS write failure did not fail closed');
   try{await stagingDir.getFileHandle(writeFailureId+'.part');throw Error('OPFS write failure left a partial file');}catch(e){if(e.message==='OPFS write failure left a partial file')throw e;}
   const createFailureId='2123456789abcdef01234567';failMetadata=true;let createFailed=false;
   try{await faultApi.create({id:createFailureId,peer:'peer-original',room:'room-test',name:'create-failure.bin',size:65536});}catch{createFailed=true;}failMetadata=false;
   if(!createFailed||(await faultApi.list()).some(x=>x.id===createFailureId))throw Error('create metadata failure left a checkpoint');
   try{await stagingDir.getFileHandle(createFailureId+'.part');throw Error('create metadata failure left an OPFS partial');}catch(e){if(e.message==='create metadata failure left an OPFS partial')throw e;}
   const commitFailureId='3123456789abcdef01234567',commitStage=await faultApi.create({id:commitFailureId,peer:'peer-original',room:'room-test',name:'commit-failure.bin',size:65536},{checkpointBytes:65536});
   failMetadata=true;let commitFailed=false;try{await faultApi.append(commitStage,new Uint8Array(65536));}catch{commitFailed=true;}failMetadata=false;
   if(!commitFailed||!commitStage.closed||(await faultApi.list()).some(x=>x.id===commitFailureId))throw Error('commit metadata failure did not fail closed');
   try{await stagingDir.getFileHandle(commitFailureId+'.part');throw Error('commit metadata failure left an OPFS partial');}catch(e){if(e.message==='commit metadata failure left an OPFS partial')throw e;}
   let failClose=true;const closeEnv={navigator:globalThis.navigator,indexedDB:globalThis.indexedDB};closeEnv.__stagingTestHooks={beforeClose:()=>{if(failClose)throw Error('synthetic OPFS close failure');}};
   const closeApi=await DeviceBridgeStaging.createAPI(closeEnv),closeId='5123456789abcdef01234567',closeStage=await closeApi.create({id:closeId,peer:'peer-original',room:'room-test',name:'close-failure.bin',size:65536},{checkpointBytes:65536});
   let closeFailed=false;try{await closeApi.append(closeStage,new Uint8Array(65536));}catch{closeFailed=true;}failClose=false;
   if(!closeFailed||!closeStage.closed||(await closeApi.list()).some(x=>x.id===closeId))throw Error('OPFS close failure did not fail closed');
   try{await stagingDir.getFileHandle(closeId+'.part');throw Error('OPFS close failure left a partial file');}catch(e){if(e.message==='OPFS close failure left a partial file')throw e;}
   const expectedSize=256*1024;\n   const activeId='7123456789abcdef01234567',active=await api.create({id:activeId,peer:'peer-original',room:'room-test',name:'active-before-first-checkpoint.bin',size:65536},{checkpointBytes:65536});
   const activePartial=await stagingDir.getFileHandle(activeId+'.part');
   if((await api.list()).some(row=>row.id===activeId))throw Error('zero-byte active stage was exposed as resumable');
   if((await activePartial.getFile()).size!==0)throw Error('active zero-byte staging file disappeared during listing');
   await api.append(active,new Uint8Array(65536));
   if(!(await api.list()).some(row=>row.id===activeId&&row.bytes===65536))throw Error('active stage was not listed after its first committed prefix');
   await api.discard(active);
   const id='0123456789abcdef01234567',peer='peer-original',room='room-test',name='staged.bin';
   const expected=new Uint8Array(256*1024);for(let i=0;i<expected.length;i++)expected[i]=i%251;
   let stage=await api.create({id,peer,room,name,size:expected.length},{checkpointBytes:64*1024});
   const first=await api.append(stage,expected.slice(0,128*1024));
   if(!first.committed||first.bytes!==128*1024)throw Error('checkpoint was not committed at the configured bound');
   await stage.writer.abort();stage.writer=null;
   let wrongPeer=false;try{await api.resume({id,peer:'different-peer',room,name,size:expected.length});}catch{wrongPeer=true;}
   if(!wrongPeer)throw Error('staging accepted a different peer');
   stage=await api.resume({id,peer,room,name,size:expected.length});
   if(stage.offset!==128*1024)throw Error('resume did not use the committed prefix');
   await api.append(stage,expected.slice(128*1024));
   const targetDir=await navigator.storage.getDirectory(),target=await targetDir.getFileHandle('staging-published-test.bin',{create:true});
   const result=await api.publish(stage,target);
   const file=await target.getFile(),actual=new Uint8Array(await file.arrayBuffer());
   if(result.bytes!==expected.length||actual.length!==expected.length||actual.some((v,i)=>v!==expected[i]))throw Error('published bytes differ from original');
   if((await api.list()).length!==0)throw Error('completed checkpoint metadata was not cleaned');
   // Once the destination writer closes, transient checkpoint-cleanup failure
   // must not report a failed publication or suppress the sender receipt.
   let failCleanupOnce=true;const cleanupId='7123456789abcdef01234567';
   const cleanupEnv={navigator:globalThis.navigator,indexedDB:globalThis.indexedDB};
   cleanupEnv.__stagingTestHooks={beforeRemoveMeta:id=>{if(id===cleanupId&&failCleanupOnce){failCleanupOnce=false;throw Error('synthetic transient metadata cleanup failure');}}};
   const cleanupApi=await DeviceBridgeStaging.createAPI(cleanupEnv);
   const cleanupStage=await cleanupApi.create({id:cleanupId,peer,room,name:'cleanup-retry.bin',size:expected.length},{checkpointBytes:expected.length});
   await cleanupApi.append(cleanupStage,expected);
   const cleanupTarget=await targetDir.getFileHandle('cleanup-retry-published.bin',{create:true});
   const cleanupResult=await cleanupApi.publish(cleanupStage,cleanupTarget);
   const cleanupFile=await cleanupTarget.getFile();
   if(cleanupResult.bytes!==expected.length||cleanupFile.size!==expected.length)throw Error('transient metadata cleanup changed successful publication');
   if((await cleanupApi.list()).some(row=>row.id===cleanupId))throw Error('transient metadata cleanup left a stale checkpoint');
   const retryId='7123456789abcdef01234567',retryStage=await api.create({id:retryId,peer,room,name:'retry-publication.bin',size:expected.length},{checkpointBytes:expected.length});
   await api.append(retryStage,expected);
   let failedWrites=0,abortedDestination=false;
   const failingDestination={createWritable:async()=>({write:async()=>{if(++failedWrites===2)throw Error('simulated destination disk full');},close:async()=>{throw Error('failed destination must not close');},abort:async()=>{abortedDestination=true;}})};
   let destinationFailure=false;try{await api.publish(retryStage,failingDestination);}catch{destinationFailure=true;}
   if(!destinationFailure||!abortedDestination)throw Error('failed destination write was not aborted');
   if(!(await api.list()).some(row=>row.id===retryId))throw Error('destination failure discarded the resumable staged checkpoint');
   const retryTarget=await targetDir.getFileHandle('staging-published-retry-test.bin',{create:true});
   const retryResult=await api.publish(retryStage,retryTarget),retryFile=await retryTarget.getFile(),retryBytes=new Uint8Array(await retryFile.arrayBuffer());
   if(retryResult.bytes!==expected.length||retryBytes.length!==expected.length||retryBytes.some((v,i)=>v!==expected[i]))throw Error('retry after destination failure did not publish the original bytes');
   if((await api.list()).some(row=>row.id===retryId))throw Error('successful retry retained its checkpoint');

   const finalTamperId='6123456789abcdef01234567',finalTamper=await api.create({id:finalTamperId,peer,room,name:'tampered-final.bin',size:expected.length},{checkpointBytes:expected.length});
   await api.append(finalTamper,expected);
   const finalTamperHandle=await stagingDir.getFileHandle(finalTamperId+'.part'),finalTamperWriter=await finalTamperHandle.createWritable({keepExistingData:true});
   await finalTamperWriter.seek(0);await finalTamperWriter.write(new Uint8Array([77]));await finalTamperWriter.close();
   const forbiddenTarget=await targetDir.getFileHandle('tampered-final-must-not-publish.bin',{create:true});let finalTamperRejected=false;
   try{await api.publish(finalTamper,forbiddenTarget);}catch{finalTamperRejected=true;}
   if(!finalTamperRejected)throw Error('tampered staged bytes were published');
   if((await forbiddenTarget.getFile()).size!==0)throw Error('destination was modified before final integrity verification');
   await api.discard(finalTamper);
   let mismatch=false;
   const badId='1123456789abcdef01234567',bad=await api.create({id:badId,peer,room,name,size:expected.length},{checkpointBytes:64*1024});
   await api.append(bad,expected.slice(0,128*1024));await bad.writer.abort();bad.writer=null;
   const dir=await navigator.storage.getDirectory(),staging=await dir.getDirectoryHandle('devicebridge-staging-v1');
   const handle=await staging.getFileHandle(badId+'.part'),writer=await handle.createWritable();
   await writer.write(new Uint8Array([99]));await writer.close();
   try{await api.resume({id:badId,peer,room,name,size:expected.length});}catch{mismatch=true;}
   if(!mismatch)throw Error('tampered staged prefix was accepted');
   await api.discard(bad);
   const expiredId='2123456789abcdef01234567',expired=await api.create({id:expiredId,peer,room,name,size:expected.length});
   await api.append(expired,expected.slice(0,128*1024));await expired.writer.abort();expired.writer=null;
   const db=await new Promise((resolve,reject)=>{const q=indexedDB.open('DeviceBridgeStaging',1);q.onsuccess=()=>resolve(q.result);q.onerror=()=>reject(q.error);});
   await new Promise((resolve,reject)=>{const tx=db.transaction('checkpoints','readwrite'),store=tx.objectStore('checkpoints'),q=store.get(expiredId);q.onsuccess=()=>{const row=q.result;row.expires=Date.now()-1;store.put(row);};tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db.close();
   const expiredRows=await api.list(),expiredFile=await (async()=>{try{return await (await (await navigator.storage.getDirectory()).getDirectoryHandle('devicebridge-staging-v1')).getFileHandle(expiredId+'.part');}catch{return null;}})();
   if(expiredRows.some(row=>row.id===expiredId)||expiredFile)throw Error('expired checkpoint or partial bytes were retained');
   const invalidExpiryId='3123456789abcdef01234567',invalidExpiry=await api.create({id:invalidExpiryId,peer,room,name,size:expected.length});
   await api.append(invalidExpiry,expected.slice(0,128*1024));await invalidExpiry.writer.abort();invalidExpiry.writer=null;
   const db2=await new Promise((resolve,reject)=>{const q=indexedDB.open('DeviceBridgeStaging',1);q.onsuccess=()=>resolve(q.result);q.onerror=()=>reject(q.error);});
   await new Promise((resolve,reject)=>{const tx=db2.transaction('checkpoints','readwrite'),store=tx.objectStore('checkpoints'),q=store.get(invalidExpiryId);q.onsuccess=()=>{const row=q.result;row.expires=NaN;store.put(row);};tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db2.close();
   let invalidExpiryRejected=false;try{await api.resume({id:invalidExpiryId,peer,room,name,size:expected.length});}catch{invalidExpiryRejected=true;}
   if(!invalidExpiryRejected)throw Error('checkpoint with a non-finite expiry was accepted');
   if((await api.list()).some(row=>row.id===invalidExpiryId))throw Error('malformed expiry checkpoint was retained');
   const invalidTimestampId='4123456789abcdef01234567',invalidTimestamp=await api.create({id:invalidTimestampId,peer,room,name,size:expected.length});
   await api.append(invalidTimestamp,expected.slice(0,128*1024));await invalidTimestamp.writer.abort();invalidTimestamp.writer=null;
   const timestampDb=await new Promise((resolve,reject)=>{const q=indexedDB.open('DeviceBridgeStaging',1);q.onsuccess=()=>resolve(q.result);q.onerror=()=>reject(q.error);});
   await new Promise((resolve,reject)=>{const tx=timestampDb.transaction('checkpoints','readwrite'),store=tx.objectStore('checkpoints'),q=store.get(invalidTimestampId);q.onsuccess=()=>{const row=q.result;row.updated=NaN;store.put(row);};tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});timestampDb.close();
   let invalidTimestampRejected=false;try{await api.resume({id:invalidTimestampId,peer,room,name,size:expected.length});}catch{invalidTimestampRejected=true;}
   if(!invalidTimestampRejected)throw Error('checkpoint with a non-finite update timestamp was accepted for direct resume');
   if((await api.list()).some(row=>row.id===invalidTimestampId))throw Error('malformed timestamp checkpoint was retained');

   const corruptId='6123456789abcdef01234567',corrupt=await api.create({id:corruptId,peer,room,name,size:expected.length});
   await api.append(corrupt,expected.slice(0,128*1024));await corrupt.writer.abort();corrupt.writer=null;
   const corruptDb=await new Promise((resolve,reject)=>{const q=indexedDB.open('DeviceBridgeStaging',1);q.onsuccess=()=>resolve(q.result);q.onerror=()=>reject(q.error);});
   await new Promise((resolve,reject)=>{const tx=corruptDb.transaction('checkpoints','readwrite'),store=tx.objectStore('checkpoints'),q=store.get(corruptId);q.onsuccess=()=>{const row=q.result;row.bytes=-1;row.crc='not-a-crc';store.put(row);};tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});corruptDb.close();
   if((await api.list()).some(row=>row.id===corruptId))throw Error('malformed checkpoint metadata was exposed as resumable');
   let corruptFileRetained=true;try{await stagingDir.getFileHandle(corruptId+'.part');}catch{corruptFileRetained=false;}
   if(corruptFileRetained)throw Error('malformed checkpoint metadata left partial bytes behind');
   const orphanId='7123456789abcdef01234567';
   const orphan=await stagingDir.getFileHandle(orphanId+'.part',{create:true}),orphanWriter=await orphan.createWritable();await orphanWriter.write(new Uint8Array([1,2,3]));await orphanWriter.close();
   const sweepEnv={navigator:globalThis.navigator,indexedDB:globalThis.indexedDB,__stagingOrphanGraceMs:0},sweepApi=await DeviceBridgeStaging.createAPI(sweepEnv);
   await sweepApi.list();let orphanRetained=true;try{await stagingDir.getFileHandle(orphanId+'.part');}catch{orphanRetained=false;}
   if(orphanRetained)throw Error('unindexed OPFS partial survived orphan sweep');
   let scannedEntries=0,iteratorClosed=false;const boundedDir={entries:()=>({[Symbol.asyncIterator]:()=>({next:async()=>{if(scannedEntries===400)return {done:true};const name='unrelated-'+scannedEntries+'.tmp';scannedEntries++;return {done:false,value:[name,{kind:'file'}]};},return:async()=>{iteratorClosed=true;return {done:true};}})}),removeEntry:async()=>{}};
   const boundedEnv={navigator:{storage:{getDirectory:async()=>({getDirectoryHandle:async()=>boundedDir})}},indexedDB:globalThis.indexedDB};
   const boundedApi=await DeviceBridgeStaging.createAPI(boundedEnv);await boundedApi.list();
   if(scannedEntries!==256)throw Error('orphan cleanup scan was not capped at 256 entries: '+scannedEntries);
   if(!iteratorClosed)throw Error('orphan cleanup did not close its iterator after reaching the scan cap');
   return {committed:first.bytes,resumed:128*1024,published:result.bytes,crc:result.crc,wrongPeerRejected:wrongPeer,tamperedPrefixRejected:mismatch,expiredCheckpointPurged:!expiredFile,orphanPartialPurged:!orphanRetained,cleanup:(await api.list()).length===0};
  }""")
  assert staging_result['wrongPeerRejected'] and staging_result['tamperedPrefixRejected'] and staging_result['expiredCheckpointPurged'] and staging_result['orphanPartialPurged'] and staging_result['cleanup']
  a.click('#theme'); expect(a.locator('html')).to_have_attribute('data-theme','light'); a.reload(); expect(a.locator('html')).to_have_attribute('data-theme','light'); a.check('#historyEnabled'); b.check('#historyEnabled');
  a.fill('#name','Laptop'); a.click('#create'); expect(a.locator('#roomCode')).not_to_have_text(''); code=a.locator('#roomCode').inner_text(); expect(a.locator('#qr')).to_be_visible(); a.wait_for_function("document.querySelector('#qr').complete && document.querySelector('#qr').naturalWidth > 0")
  b.fill('#name','Phone'); b.fill('#roomInput',code); b.click('#joinForm button'); expect(a.locator('#recipient option')).to_have_text('Phone',timeout=15000); expect(b.locator('#recipient option')).to_have_text('Laptop',timeout=15000)
  a.fill('#message','Hello from laptop'); a.click('#sendText'); expect(b.locator('#activity')).to_contain_text('Hello from laptop'); b.fill('#message','Hello from phone'); b.click('#sendText'); expect(a.locator('#activity')).to_contain_text('Hello from phone')
  a.fill('#sharedNote','Room note from laptop'); expect(b.locator('#sharedNote')).to_have_value('Room note from laptop')
  b.fill('#sharedNote','Updated by phone'); expect(a.locator('#sharedNote')).to_have_value('Updated by phone')
  a.click('#diagnostics'); expect(a.locator('#diagnosticResult')).to_contain_text('Signaling: connected')
  a.context.grant_permissions(['clipboard-read','clipboard-write'])
  a.evaluate("navigator.clipboard.writeText('clipboard sample')")
  a.click('#pasteClipboard'); expect(a.locator('#message')).to_have_value('clipboard sample')
  a.click('#sendText'); expect(b.locator('#activity')).to_contain_text('clipboard sample')
  # Deliberately close one channel and require a fresh open connection before sending files.
  a.evaluate("window.testOldPeer = Array.from(peers.values())[0]; window.testOldPeer.dc.close()")
  deadline=time.monotonic()+20
  while time.monotonic()<deadline:
   if a.evaluate("() => Array.from(peers.values()).some(p => p !== window.testOldPeer && p.dc?.readyState === 'open')"): break
   time.sleep(.2)
  else: raise AssertionError("Peer did not reconnect with a new open channel")
  expect(b.locator('#recipient option')).to_have_text('Laptop',timeout=15000)
  expect(a.locator('#sharedNote')).to_have_value('Updated by phone')
  a.fill('#message','Recovered connection'); a.click('#sendText'); expect(b.locator('#activity')).to_contain_text('Recovered connection')
  payload=bytes(range(256))*4096
  a.set_input_files('#files',{'name':'test.bin','mimeType':'application/octet-stream','buffer':payload}); a.click('#sendFiles'); b.get_by_role('button',name='Accept',exact=True).click(); expect(a.locator('#activity')).to_contain_text('Delivered',timeout=15000)
  with b.expect_download() as d: b.get_by_role('button',name='Download',exact=True).click()
  assert Path(d.value.path()).read_bytes()==payload
  expect(b.locator('#activity')).to_contain_text('CRC32 verified')
  # Pause immediately after accepting a deliberately larger transfer.
  a.evaluate("() => { const old=window.setTimeout; window.testOriginalSetTimeout=old; }")
  a.set_input_files('#files',{'name':'pause.bin','mimeType':'application/octet-stream','buffer':payload*8})
  a.click('#sendFiles')
  # Schedule the pause at the first streaming task, before the first binary chunk.
  a.evaluate("() => { const original=stream; window.testOriginalStream=original; stream=(p,t)=>{ const result=original(p,t); if(t.pauseButton) togglePause(p,t); return result; }; }")
  b.get_by_role('button',name='Accept',exact=True).click()
  expect(a.get_by_role('button',name='Resume',exact=True)).to_be_visible()
  expect(b.locator('#activity')).to_contain_text('Paused by sender')
  a.click('button:has-text("Resume")')
  expect(b.locator('#activity .item').filter(has_text='pause.bin')).to_contain_text('CRC32 verified',timeout=30000)
  with b.expect_download() as paused_dl: b.locator('#activity .item').filter(has_text='pause.bin').get_by_role('button',name='Download',exact=True).click()
  assert Path(paused_dl.value.path()).read_bytes()==payload*8
  a.evaluate("() => { stream=window.testOriginalStream; }")
  expect(a.locator('#savedHistory')).to_contain_text('test.bin'); expect(b.locator('#savedHistory')).to_contain_text('test.bin')
  import base64
  png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/x3sAAAAASUVORK5CYII=')
  a.set_input_files('#files',{'name':'preview.png','mimeType':'image/png','buffer':png}); a.click('#sendFiles'); b.get_by_role('button',name='Accept',exact=True).click(); b.get_by_role('button',name='Preview',exact=True).click(); expect(b.locator('img.media-preview')).to_be_visible(); b.get_by_role('button',name='Hide preview',exact=True).click(); expect(b.locator('img.media-preview')).to_have_count(0)
  # Exercise the actual disk-write path using a controlled picker substitute.
  b.evaluate("() => { window.showSaveFilePicker = async () => (await navigator.storage.getDirectory()).getFileHandle('disk-test.bin',{create:true}); }")
  a.set_input_files('#files',{'name':'disk-test.bin','mimeType':'application/octet-stream','buffer':payload*4})
  a.click('#sendFiles'); b.get_by_role('button',name='Save to disk',exact=True).click()
  expect(b.locator('#activity .item').filter(has_text='disk-test.bin')).to_contain_text('Saved to disk',timeout=30000)
  expect(a.locator('#activity .item').filter(has_text='disk-test.bin')).to_contain_text('Delivered')
  assert b.evaluate("async () => { const f=await (await (await navigator.storage.getDirectory()).getFileHandle('disk-test.bin')).getFile(); const bytes=new Uint8Array(await f.arrayBuffer()); return bytes.length===4194304 && bytes.every((v,i)=>v===i%256); }")
  # A rejected disk write must abort exactly once, never close or acknowledge.
  b.evaluate("() => { window.writeFailure={aborts:0,closes:0}; window.showSaveFilePicker=async()=>({createWritable:async()=>({write:async()=>{throw new Error('synthetic write failure')},close:async()=>{window.writeFailure.closes++},abort:async()=>{window.writeFailure.aborts++}})}); }")
  a.set_input_files('#files',{'name':'disk-write-failure.bin','mimeType':'application/octet-stream','buffer':payload})
  a.click('#sendFiles'); b.get_by_role('button',name='Save to disk',exact=True).click()
  expect(b.locator('#activity .item').filter(has_text='disk-write-failure.bin')).to_contain_text('Disk write failed',timeout=30000)
  expect(a.locator('#activity .item').filter(has_text='disk-write-failure.bin')).to_contain_text('Cancelled by recipient',timeout=15000)
  expect(a.locator('#activity .item').filter(has_text='disk-write-failure.bin')).not_to_contain_text('Delivered')
  assert b.evaluate("() => window.writeFailure.aborts===1 && window.writeFailure.closes===0 && checkpoints.size===0")
  # A failed disk close must abort the writer and never acknowledge delivery.
  b.evaluate("() => { window.diskAbortCount=0; window.showSaveFilePicker=async()=>({createWritable:async()=>({write:async()=>{},close:async()=>{throw new Error('synthetic close failure')},abort:async()=>{window.diskAbortCount++}})}); }")
  a.set_input_files('#files',{'name':'disk-failure.bin','mimeType':'application/octet-stream','buffer':payload})
  a.click('#sendFiles'); b.get_by_role('button',name='Save to disk',exact=True).click()
  expect(b.locator('#activity .item').filter(has_text='disk-failure.bin')).to_contain_text('Unable to finalize file',timeout=30000)
  b.wait_for_function("window.diskAbortCount===1")
  expect(a.locator('#activity .item').filter(has_text='disk-failure.bin')).to_contain_text('Cancelled by recipient',timeout=15000)
  expect(a.locator('#activity .item').filter(has_text='disk-failure.bin')).not_to_contain_text('Delivered')
  b.evaluate("() => { window.showSaveFilePicker=async()=> (await navigator.storage.getDirectory()).getFileHandle('disk-retry.bin',{create:true}); }")
  a.set_input_files('#files',{'name':'disk-retry.bin','mimeType':'application/octet-stream','buffer':payload})
  a.click('#sendFiles'); b.get_by_role('button',name='Save to disk',exact=True).click()
  expect(a.locator('#activity .item').filter(has_text='disk-retry.bin')).to_contain_text('Delivered',timeout=30000)
  assert b.evaluate("async () => { const f=await (await (await navigator.storage.getDirectory()).getFileHandle('disk-retry.bin')).getFile(); const bytes=new Uint8Array(await f.arrayBuffer()); return bytes.length===1048576 && bytes.every((v,i)=>v===i%256); }")
  # Cancel a paused disk transfer before any delivery acknowledgement.
  b.evaluate("() => { window.cancelDiskAborts=0; window.showSaveFilePicker=async()=>({createWritable:async()=>({write:async()=>{},close:async()=>{},abort:async()=>{window.cancelDiskAborts++}})}); }")
  a.evaluate("() => { window.diskCancelOriginalStream=stream; stream=(p,t)=>{const result=window.diskCancelOriginalStream(p,t); if(t.pauseButton)togglePause(p,t); return result;}; }")
  a.set_input_files('#files',{'name':'disk-cancel.bin','mimeType':'application/octet-stream','buffer':payload*4})
  a.click('#sendFiles'); b.get_by_role('button',name='Save to disk',exact=True).click()
  expect(a.get_by_role('button',name='Resume',exact=True)).to_be_visible()
  a.locator('#activity .item').filter(has_text='disk-cancel.bin').get_by_role('button',name='Cancel',exact=True).click()
  expect(b.locator('#activity .item').filter(has_text='disk-cancel.bin')).to_contain_text('Cancelled by sender')
  b.wait_for_function("window.cancelDiskAborts===1")
  expect(a.locator('#activity .item').filter(has_text='disk-cancel.bin')).not_to_contain_text('Delivered')
  a.evaluate("() => { stream=window.diskCancelOriginalStream; }")
  # A disconnected disk transfer must release its writer without retaining a checkpoint.
  b.evaluate("() => { window.disconnectDiskAborts=0; window.showSaveFilePicker=async()=>({createWritable:async()=>({write:async()=>{},close:async()=>{},abort:async()=>{window.disconnectDiskAborts++}})}); }")
  a.evaluate("() => { window.diskDisconnectOriginalStream=stream; stream=(p,t)=>{const result=window.diskDisconnectOriginalStream(p,t); if(t.pauseButton)togglePause(p,t); return result;}; }")
  a.set_input_files('#files',{'name':'disk-disconnect.bin','mimeType':'application/octet-stream','buffer':payload*4})
  a.click('#sendFiles'); b.get_by_role('button',name='Save to disk',exact=True).click()
  expect(a.get_by_role('button',name='Resume',exact=True)).to_be_visible()
  b.evaluate("() => Array.from(peers.values())[0].dc.close()")
  b.wait_for_function("() => window.disconnectDiskAborts===1")
  expect(a.locator('#activity .item').filter(has_text='disk-disconnect.bin')).to_contain_text('cannot resume yet',timeout=20000)
  expect(a.locator('#activity .item').filter(has_text='disk-disconnect.bin')).not_to_contain_text('Delivered')
  assert b.evaluate("() => checkpoints.size===0")
  a.evaluate("() => { stream=window.diskDisconnectOriginalStream; }")
  expect(a.locator('#recipient option')).to_have_text('Phone',timeout=20000)
  expect(b.locator('#recipient option')).to_have_text('Laptop',timeout=20000)
  # A fresh direct-save transfer after reconnect must deliver the complete payload.
  b.evaluate("() => { window.showSaveFilePicker=async()=> (await navigator.storage.getDirectory()).getFileHandle('disk-reconnect-retry.bin',{create:true}); }")
  a.set_input_files('#files',{'name':'disk-reconnect-retry.bin','mimeType':'application/octet-stream','buffer':payload})
  a.click('#sendFiles'); b.get_by_role('button',name='Save to disk',exact=True).click()
  expect(b.locator('#activity .item').filter(has_text='disk-reconnect-retry.bin')).to_contain_text('Saved to disk',timeout=30000)
  expect(a.locator('#activity .item').filter(has_text='disk-reconnect-retry.bin')).to_contain_text('Delivered',timeout=30000)
  assert b.evaluate("async () => { const f=await (await (await navigator.storage.getDirectory()).getFileHandle('disk-reconnect-retry.bin')).getFile(); const bytes=new Uint8Array(await f.arrayBuffer()); return bytes.length===1048576 && bytes.every((v,i)=>v===i%256); }")
  assert b.evaluate("() => checkpoints.size===0 && window.disconnectDiskAborts===1")
  # Interrupt a memory transfer after the receiver has retained a verified prefix.
  a.evaluate("() => { window.recoveryOriginalStats=transferStats; transferStats=(act,n,total,verb)=>{window.recoveryOriginalStats(act,n,total,verb); const p=Array.from(peers.values())[0],t=p?.sending; if(t?.f.name==='recover.bin' && !t.paused && !window.didRecoveryPause && n>=1048576){window.didRecoveryPause=true;togglePause(p,t);} }; }")
  a.set_input_files('#files',{'name':'recover.bin','mimeType':'application/octet-stream','buffer':payload*8})
  a.click('#sendFiles'); b.get_by_role('button',name='Accept',exact=True).click()
  expect(a.get_by_role('button',name='Resume',exact=True)).to_be_visible()
  deadline=time.monotonic()+10
  while time.monotonic()<deadline:
   if b.evaluate("() => Array.from(peers.values())[0]?.receiving?.bytes>=1048576"): break
   time.sleep(.1)
  else: raise AssertionError("No partial bytes received before interruption")
  b.evaluate("() => Array.from(peers.values())[0].dc.close()")
  expect(b.locator('#activity .item').filter(has_text='recover.bin')).to_contain_text('retained for 5 minutes')
  expect(a.locator('#recipient option')).to_have_text('Phone',timeout=20000)
  expect(b.locator('#recipient option')).to_have_text('Laptop',timeout=20000)
  a.get_by_role('button',name='Resume interrupted',exact=True).click()
  expect(b.locator('#activity .item').filter(has_text='recover.bin')).to_contain_text('Resume from 1.0 MiB')
  b.get_by_role('button',name='Resume receiving',exact=True).click()
  item=b.locator('#activity .item').filter(has_text='recover.bin')
  expect(item).to_contain_text('CRC32 verified',timeout=30000)
  with b.expect_download() as recovered: item.get_by_role('button',name='Download',exact=True).click()
  assert Path(recovered.value.path()).read_bytes()==payload*8
  a.evaluate("() => { transferStats=window.recoveryOriginalStats; }")
  from zipfile import ZipFile
  with b.expect_download() as batch: b.click('#downloadZip')
  with ZipFile(batch.value.path()) as z:
   assert z.testzip() is None
   assert z.read('test.bin')==payload
   assert z.read('preview.png')==png
  import tempfile
  with tempfile.TemporaryDirectory() as temp:
   folder=Path(temp)/'sample-folder'; folder.mkdir(); (folder/'hello.txt').write_text('hello'); (folder/'nested').mkdir(); (folder/'nested'/'world.txt').write_text('world')
   a.set_input_files('#folder',str(folder)); expect(a.locator('#queue')).to_contain_text('sample-folder.zip')
   a.click('#sendFiles'); b.get_by_role('button',name='Accept',exact=True).click()
   item=b.locator('#activity .item').filter(has_text='sample-folder.zip')
   with b.expect_download() as folder_dl: item.get_by_role('button',name='Download',exact=True).click()
   with ZipFile(folder_dl.value.path()) as z:
    assert z.testzip() is None
    assert z.read('sample-folder/hello.txt')==b'hello'
    assert z.read('sample-folder/nested/world.txt')==b'world'
  b.click('#clearHistory'); expect(b.locator('#savedHistory')).to_contain_text('No saved file history')
  a.set_input_files('#files',{'name':'decline.txt','mimeType':'text/plain','buffer':b'no'}); a.click('#sendFiles'); b.get_by_role('button',name='Decline',exact=True).click(); expect(a.locator('#activity')).to_contain_text('Declined or recipient busy')
  declined=a.locator('#activity .item').filter(has_text='decline.txt')
  expect(a.locator('#queueCount')).to_have_text('No files selected')
  declined.get_by_role('button',name='Return to queue',exact=True).click()
  expect(a.locator('#queueCount')).to_contain_text('1 selected')
  expect(a.locator('#queue')).to_contain_text('decline.txt')
  expect(declined.get_by_role('button',name='Return to queue',exact=True)).to_have_count(0)
  a.click('#clearQueue'); expect(a.locator('#queueCount')).to_have_text('No files selected')
  # Keep a queued transfer and draft bound to the selected recipient when another peer is ready.
  other=browser.new_page(); other.goto('http://localhost:3418'); other.fill('#name','Tablet')
  other.fill('#roomInput',code); other.click('#joinForm button')
  expect(a.locator('#recipient option').filter(has_text='Tablet')).to_have_count(1,timeout=20000)
  expect(a.locator('#recipient option:checked')).to_have_text('Phone')
  a.set_input_files('#files',{'name':'recipient-change.txt','mimeType':'text/plain','buffer':b'explicit retry'})
  a.fill('#message','Explicitly choose the next recipient')
  b.click('#leave'); expect(b.locator('#sharedNote')).to_have_value('')
  expect(a.locator('#recipient option:checked')).to_have_text('Choose a connected device')
  expect(a.locator('#recipientStatus')).to_contain_text('Previous recipient unavailable')
  expect(a.locator('#sendFiles')).to_be_disabled(); expect(a.locator('#sendText')).to_be_disabled()
  expect(a.locator('#queue')).to_contain_text('recipient-change.txt')
  expect(a.locator('#message')).to_have_value('Explicitly choose the next recipient')
  expect(other.locator('#activity')).not_to_contain_text('recipient-change.txt')
  a.select_option('#recipient',label='Tablet')
  expect(a.locator('#recipientStatus')).to_have_text(''); expect(a.locator('#sendFiles')).to_be_enabled()
  a.click('#sendFiles'); other.get_by_role('button',name='Accept',exact=True).click()
  item=other.locator('#activity .item').filter(has_text='recipient-change.txt')
  expect(item).to_contain_text('CRC32 verified',timeout=15000)
  with other.expect_download() as chosen_dl: item.get_by_role('button',name='Download',exact=True).click()
  assert Path(chosen_dl.value.path()).read_bytes()==b'explicit retry'
  expect(a.locator('#activity .item').filter(has_text='recipient-change.txt')).to_contain_text('Delivered')
  a.fill('#message',''); other.click('#leave'); other.close()
  expect(a.locator('#recipient option')).to_have_text('No connected devices'); b.evaluate("navigator.serviceWorker.ready")
  # A disconnected recipient must not consume newly queued files.
  a.set_input_files('#files',{'name':'offline-queue.txt','mimeType':'text/plain','buffer':b'queued'})
  expect(a.locator('#queueCount')).to_contain_text('1 selected')
  expect(a.locator('#sendFiles')).to_be_disabled()
  expect(a.locator('#queue')).to_contain_text('offline-queue.txt')
  a.click('#clearQueue'); expect(a.locator('#queueCount')).to_have_text('No files selected')
  b.wait_for_function("navigator.serviceWorker.controller !== null")
  b.context.set_offline(True); b.reload(); expect(b.locator('#offlineBanner')).to_be_visible(); b.click('#create'); expect(b.locator('#notice')).to_contain_text('Connect to the internet')
  b.context.set_offline(False)
  # Test strict mode independently from the default compatibility flow.
  c=browser.new_page(); e=browser.new_page()
  for page in [c,e]:
   page.goto('http://localhost:3418'); page.check('#strictPairing'); page.on('dialog',lambda d:d.accept())
  c.fill('#name','Verified laptop'); c.click('#create'); expect(c.locator('#roomCode')).not_to_have_text('')
  e.fill('#name','Verified phone'); e.fill('#roomInput',c.locator('#roomCode').inner_text()); e.click('#joinForm button')
  expect(c.get_by_role('button',name='Verify code',exact=True)).to_be_visible(timeout=15000)
  expect(e.get_by_role('button',name='Verify code',exact=True)).to_be_visible(timeout=15000)
  assert c.locator('.pair-code').inner_text()==e.locator('.pair-code').inner_text()
  expect(c.locator('#recipient option')).to_have_text('No connected devices')
  c.fill('#message','Protected message'); expect(c.locator('#sendText')).to_be_disabled()
  c.get_by_role('button',name='Verify code',exact=True).click(); e.get_by_role('button',name='Verify code',exact=True).click()
  expect(c.locator('#recipient option')).to_have_text('Verified phone'); c.click('#sendText')
  expect(e.locator('#activity')).to_contain_text('Protected message')
  # Use a generated video track in CI; native screen-picker UI requires manual testing.
  c.evaluate("() => { navigator.mediaDevices.getDisplayMedia=async()=>{const canvas=document.createElement('canvas');canvas.width=320;canvas.height=180;const ctx=canvas.getContext('2d');ctx.fillStyle='green';ctx.fillRect(0,0,320,180);const stream=canvas.captureStream(10);window.testScreenStream=stream;window.testScreenCanvas=canvas;window.testScreenInterval=setInterval(()=>{ctx.fillRect(0,0,320,180)},100);return stream;}; screenUI(); }")
  c.click('#startScreen'); expect(e.locator('#screenConsent')).to_be_visible()
  expect(e.locator('#screenVideo')).to_be_hidden()
  e.click('#acceptScreen'); expect(e.locator('#screenVideo')).to_be_visible(timeout=20000)
  deadline=time.monotonic()+20
  while time.monotonic()<deadline:
   if e.evaluate("() => document.querySelector('#screenVideo').videoWidth>0"): break
   time.sleep(.2)
  else: raise AssertionError("No live screen video frames")
  c.click('#stopScreen'); expect(e.locator('#screenVideo')).to_be_hidden()
  assert c.evaluate("() => window.testScreenStream.getTracks().every(t=>t.readyState==='ended')")
  c.evaluate("() => clearInterval(window.testScreenInterval)")
  import io, wave
  sample=io.BytesIO()
  with wave.open(sample,'wb') as wav:
   wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(8000); wav.writeframes(b'\x00\x00'*8000*20)
  media={'name':'watch.wav','mimeType':'audio/wav','buffer':sample.getvalue()}
  c.set_input_files('#watchFile',media); expect(c.locator('#startWatch')).to_be_enabled(timeout=15000)
  c.click('#startWatch'); expect(e.locator('#watchConsent')).to_be_visible()
  e.click('#acceptWatch')
  e.set_input_files('#watchFile',{'name':'different.wav','mimeType':'audio/wav','buffer':b'different'})
  expect(e.locator('#watchStatus')).to_contain_text('Different file')
  e.set_input_files('#watchFile',media)
  expect(c.locator('#watchStatus')).to_contain_text('Both devices ready',timeout=15000)
  c.evaluate("async () => { await document.querySelector('#watchPlayer').play(); }")
  e.click('#watchUnlock')
  deadline=time.monotonic()+10
  while time.monotonic()<deadline:
   if e.evaluate("() => !document.querySelector('#watchPlayer').paused"): break
   time.sleep(.2)
  else: raise AssertionError("Viewer did not play")
  c.evaluate("() => { const p=document.querySelector('#watchPlayer');p.pause();p.currentTime=10; }")
  deadline=time.monotonic()+10
  while time.monotonic()<deadline:
   if e.evaluate("() => { const p=document.querySelector('#watchPlayer');return p.paused&&Math.abs(p.currentTime-10)<1; }"): break
   time.sleep(.2)
  else: raise AssertionError("Viewer did not synchronize pause and seek")
  c.click('#stopWatch'); expect(e.locator('#stopWatch')).to_be_hidden()
  # Focused mobile workspace keeps the recipient selector and incoming activity discoverable.
  e.get_by_role('button',name='Notes',exact=True).click()
  expect(e.locator('#notesPanel')).to_be_visible(); expect(e.locator('#sendPanel')).to_be_hidden()
  expect(e.locator('#recipient')).to_be_visible()
  c.fill('#message','Focused-view notification'); c.click('#sendText')
  expect(e.locator('#incomingBanner')).to_be_visible(); e.click('#incomingBanner')
  expect(e.locator('#activityPanel')).to_be_visible(); expect(e.locator('#activity')).to_contain_text('Focused-view notification')
  expect(e.locator('#activityBadge')).to_be_hidden()
  e.fill('#activitySearch','no-such-message-xyz'); expect(e.locator('#activityFilterStatus')).to_contain_text('No matching')
  e.fill('#activitySearch','Focused-view'); expect(e.locator('#activity .item').filter(has_text='Focused-view notification')).to_be_visible()
  e.get_by_role('button',name='Overview',exact=True).click()
  expect(e.locator('#sendPanel')).to_be_visible()
  e.set_input_files('#files',{'name':'clear-me.txt','mimeType':'text/plain','buffer':b'abc'})
  expect(e.locator('#queueCount')).to_contain_text('1 selected'); e.click('#clearQueue')
  expect(e.locator('#queueCount')).to_have_text('No files selected')
  c.evaluate("() => { navigator.mediaDevices.getDisplayMedia=async()=>{throw new DOMException('cancelled','NotAllowedError')}; screenUI(); }")
  c.click('#startScreen'); expect(c.locator('#notice')).to_contain_text('cancelled or denied'); expect(c.locator('#stopScreen')).to_be_hidden()
  e.set_viewport_size({'width':320,'height':640})
  assert e.evaluate("() => document.documentElement.scrollWidth<=window.innerWidth+1")
  # Opt-in receiver reload recovery. The sender stays in the same room.
  g=browser.new_page(); h=browser.new_page()
  for page in [g,h]: page.goto('http://localhost:3418')
  h.check('#localRecovery'); g.fill('#name','Recovery sender'); g.click('#create'); expect(g.locator('#roomCode')).not_to_have_text('')
  reload_code=g.locator('#roomCode').inner_text(); h.fill('#name','Recovery receiver'); h.fill('#roomInput',reload_code); h.click('#joinForm button')
  expect(g.locator('#recipient option')).to_have_text('Recovery receiver',timeout=15000)
  g.evaluate("() => { window.reloadStats=transferStats; transferStats=(act,n,total,verb)=>{window.reloadStats(act,n,total,verb); const p=chosen(),t=p?.sending;if(t?.f.name==='reload.bin'&&!window.reloadPaused&&n>=1048576){window.reloadPaused=true;togglePause(p,t);}}; }")
  g.set_input_files('#files',{'name':'reload.bin','mimeType':'application/octet-stream','buffer':payload*8}); g.click('#sendFiles')
  h.get_by_role('button',name='Accept',exact=True).click()
  expect(h.locator('#recoveryStatus')).to_contain_text('Local checkpoint:',timeout=15000)
  h.reload(); expect(h.locator('#localRecovery')).to_be_checked()
  h.fill('#roomInput',reload_code); h.click('#joinForm button')
  expect(h.locator('#recoveryStatus')).to_contain_text('Restored',timeout=15000)
  expect(g.locator('#recipient option').filter(has_text='Recovery receiver')).to_have_count(1,timeout=15000)
  g.select_option('#recipient',label='Recovery receiver')
  g.on('dialog',lambda d:d.accept())
  g.get_by_role('button',name='Resume interrupted',exact=True).click()
  h.get_by_role('button',name='Resume receiving',exact=True).click()
  recovered_item=h.locator('#activity .item').filter(has_text='reload.bin')
  expect(recovered_item).to_contain_text('CRC32 verified',timeout=30000)
  with h.expect_download() as restored: recovered_item.get_by_role('button',name='Download',exact=True).click()
  assert Path(restored.value.path()).read_bytes()==payload*8
  assert h.evaluate("async () => !(await recoveryTransaction('readonly',(store,done)=>{const req=store.get(recoverySlot);req.onsuccess=()=>done(req.result)}))")
  # Remember verified certificates across new rooms and reloads.
  # Separate browser contexts model separate device storage and certificates.
  identity_context=browser.new_context(); i=browser.new_page(); j=identity_context.new_page()
  for page in [i,j]:
   page.goto('http://localhost:3418'); page.check('#strictPairing'); page.check('#rememberIdentity'); page.on('dialog',lambda d:d.accept())
  i.fill('#name','Trusted laptop'); i.click('#create'); expect(i.locator('#roomCode')).not_to_have_text('')
  j.fill('#name','Trusted phone'); j.fill('#roomInput',i.locator('#roomCode').inner_text()); j.click('#joinForm button')
  for page in [i,j]:
   expect(page.get_by_role('button',name='Verify code',exact=True)).to_be_visible(timeout=15000)
  assert i.locator('.pair-code').inner_text()==j.locator('.pair-code').inner_text()
  for page in [i,j]:
   page.get_by_role('button',name='Verify code',exact=True).click()
   expect(page.locator('#devices')).to_contain_text('Verified for this connection')
  persistent_identity=all('Saved browser certificate active' in page.locator('#identityStatus').inner_text() for page in [i,j])
  if persistent_identity:
   for page in [i,j]:
    page.get_by_role('button',name='Remember device',exact=True).click()
    expect(page.locator('#trustedList .history-row')).to_have_count(1)
   for page in [i,j]:
    page.click('#leave'); page.reload()
    expect(page.locator('#rememberIdentity')).to_be_checked(); page.check('#strictPairing')
   i.click('#create'); expect(i.locator('#roomCode')).not_to_have_text('')
   j.fill('#roomInput',i.locator('#roomCode').inner_text()); j.click('#joinForm button')
   expect(i.locator('#recipient option')).to_have_text('Trusted phone',timeout=15000)
   expect(j.locator('#recipient option')).to_have_text('Trusted laptop',timeout=15000)
   expect(i.locator('#devices')).to_contain_text('Recognized saved certificate')
   i.fill('#message','Remembered connection'); i.click('#sendText'); expect(j.locator('#activity')).to_contain_text('Remembered connection')
   i.locator('#trustedList').get_by_role('button',name='Forget device',exact=True).click()
   expect(i.locator('#trustedList')).to_contain_text('No remembered devices')
   expect(i.locator('#recipient option')).to_have_text('No connected devices',timeout=15000)
   i.click('#leave'); i.click('#resetIdentity'); expect(i.locator('#rememberIdentity')).not_to_be_checked()
  else:
   for page in [i,j]:
    expect(page.locator('#identityStatus')).to_contain_text('Saved identity unavailable')
    expect(page.get_by_role('button',name='Remember device',exact=True)).to_have_count(0)
    page.click('#leave')
  browser.close()
  browser.close()
  print('PASS: QR image, pairing, bidirectional text, byte-identical 1 MiB download, decline, leave, mobile layout.')
finally:
 p.terminate();p.wait()
