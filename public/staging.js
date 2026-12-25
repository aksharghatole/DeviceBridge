'use strict';
(() => {
 const DB='DeviceBridgeStaging',STORE='checkpoints',DIR='devicebridge-staging-v1';
 const MAX=1024*1024*1024,DEFAULT_STEP=1024*1024,TTL=5*60*1000,CHUNK=1024*1024,MAX_ORPHAN_SCAN=256;
 const table=Uint32Array.from({length:256},(_,i)=>{let c=i;for(let j=0;j<8;j++)c=c&1?(c>>>1)^0xedb88320:c>>>1;return c>>>0;});
 function crcChunk(crc,bytes){for(const b of new Uint8Array(bytes))crc=(crc>>>8)^table[(crc^b)&255];return crc>>>0;}
 const hex=crc=>((crc^0xffffffff)>>>0).toString(16).padStart(8,'0');
 function valid(meta){return meta&&/^[0-9a-f]{24}$/.test(meta.id)&&typeof meta.peer==='string'&&meta.peer.length>0&&meta.peer.length<=128&&typeof meta.room==='string'&&meta.room.length<=128&&typeof meta.name==='string'&&meta.name.length>0&&meta.name.length<=255&&Number.isSafeInteger(meta.size)&&meta.size>0&&meta.size<=MAX;}
 function openDB(indexedDB){return new Promise((resolve,reject)=>{const req=indexedDB.open(DB,1);req.onupgradeneeded=()=>{if(!req.result.objectStoreNames.contains(STORE))req.result.createObjectStore(STORE,{keyPath:'id'});};req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error||Error('Staging metadata unavailable'));req.onblocked=()=>reject(Error('Staging database is blocked'));});}
 function transaction(db,mode,fn){return new Promise((resolve,reject)=>{const tx=db.transaction(STORE,mode),store=tx.objectStore(STORE);let value;tx.oncomplete=()=>resolve(value);tx.onabort=()=>reject(tx.error||Error('Staging metadata transaction aborted'));tx.onerror=()=>reject(tx.error);try{fn(store,v=>value=v);}catch(e){tx.abort();reject(e);}});}
 async function createAPI(env=globalThis){
  const nav=env.navigator,storage=nav?.storage,db=await openDB(env.indexedDB);
  async function directory(create=true){if(!storage?.getDirectory)throw Error('Origin-private file storage is unsupported');const root=await storage.getDirectory();return root.getDirectoryHandle(DIR,{create});}
  async function estimate(size){if(!storage?.estimate)return {known:false};const e=await storage.estimate();if(Number.isFinite(e.quota)&&Number.isFinite(e.usage)&&e.quota-e.usage<size+Math.min(16*1024*1024,size*.02))throw Error('Not enough estimated browser storage for a safe local checkpoint');return {known:Number.isFinite(e.quota),quota:e.quota,usage:e.usage};}
  async function persist(){if(!storage?.persist) return false;try{return await storage.persist();}catch{return false;}}
  async function save(meta){await env.__stagingTestHooks?.beforeSave?.(meta);await transaction(db,'readwrite',s=>s.put(meta));}
  async function removePartial(id){try{const dir=await directory(false);await dir.removeEntry(id+'.part');}catch{}}
  async function cleanupFailedStage(stage){if(stage.writer){try{await stage.writer.abort();}catch{}stage.writer=null;}stage.closed=true;await removePartial(stage.meta.id);try{await removeMeta(stage.meta.id);}catch{}}
  async function get(id){return transaction(db,'readonly',(s,done)=>{const q=s.get(id);q.onsuccess=()=>done(q.result);});}
  async function removeMeta(id){await env.__stagingTestHooks?.beforeRemoveMeta?.(id);await transaction(db,'readwrite',s=>s.delete(id));}
  async function openWriter(handle,offset){const w=await handle.createWritable({keepExistingData:offset>0});if(offset)await w.seek(offset);return w;}
  async function commit(stage){
   if(stage.closed||!stage.writer)throw Error('Staging writer is closed');
   try{
    await env.__stagingTestHooks?.beforeClose?.(stage);await stage.writer.close();stage.writer=null;
    const file=await stage.handle.getFile();
    if(file.size!==stage.offset)throw Error('Committed staging length does not match the acknowledged offset');
   }catch(error){
    await cleanupFailedStage(stage);
    throw Error('Staging data could not be committed safely; partial data was discarded',{cause:error});
   }
   stage.committed=stage.offset;stage.meta={...stage.meta,bytes:stage.committed,crc:stage.crc,expires:Date.now()+TTL,updated:Date.now()};
   try{await save(stage.meta);}catch(error){
    stage.closed=true;stage.writer=null;await removePartial(stage.meta.id);try{await removeMeta(stage.meta.id);}catch{}
    throw Error('Checkpoint metadata could not be saved; staged data was discarded safely',{cause:error});
   }
   if(stage.committed<stage.meta.size)stage.writer=await openWriter(stage.handle,stage.committed);
   return {bytes:stage.committed,crc:hex(stage.crc),expires:stage.meta.expires};
  }
  async function create(meta,options={}){
   if(!valid(meta))throw Error('Invalid staging identity or file metadata');
   const existing=await get(meta.id);if(existing)throw Error('A staging checkpoint already exists for this transfer');
   const quota=await estimate(meta.size);const dir=await directory(true);
   const handle=await dir.getFileHandle(meta.id+'.part',{create:true});
   let writer;
   try{
    await env.__stagingTestHooks?.beforeOpenWriter?.(meta);
    writer=await handle.createWritable({keepExistingData:false});
   }catch(error){
    await removePartial(meta.id);
    throw Error('Staging writer could not be opened; partial data was discarded safely',{cause:error});
   }
   const stage={meta:{...meta,bytes:0,crc:0xffffffff,created:Date.now(),updated:Date.now(),expires:Date.now()+TTL},handle,writer,offset:0,committed:0,crc:0xffffffff,pending:0,step:Math.max(65536,Math.min(options.checkpointBytes||DEFAULT_STEP,8*1024*1024)),closed:false,quota};
   try{await save(stage.meta);}catch(error){await cleanupFailedStage(stage);throw Error('Checkpoint metadata could not be saved; staged data was discarded safely',{cause:error});}
   stage.persisted=await persist();
   return stage;
  }
  async function append(stage,chunk){
   if(!stage||stage.closed||!stage.writer)throw Error('Staging writer is not active');
   const bytes=chunk instanceof ArrayBuffer?chunk:chunk?.buffer?.slice(chunk.byteOffset,chunk.byteOffset+chunk.byteLength);
   if(!(bytes instanceof ArrayBuffer)||!bytes.byteLength||stage.offset+bytes.byteLength>stage.meta.size)throw Error('Invalid staged chunk length');
   try{await env.__stagingTestHooks?.beforeWrite?.(stage,bytes);await stage.writer.write(bytes);}catch(error){await cleanupFailedStage(stage);throw Error('Staging write failed; partial data was discarded safely',{cause:error});}stage.offset+=bytes.byteLength;stage.crc=crcChunk(stage.crc,bytes);stage.pending+=bytes.byteLength;
   if(stage.pending>=stage.step||stage.offset===stage.meta.size){const result=await commit(stage);stage.pending=0;return {...result,committed:true};}
   return {bytes:stage.committed,crc:hex(stage.crc),committed:false};
  }
  async function flush(stage){if(!stage||stage.closed)throw Error('Staging writer is closed');if(stage.offset!==stage.committed){const result=await commit(stage);stage.pending=0;return result;}return {bytes:stage.committed,crc:hex(stage.crc)};}
  async function resume(expected){
   if(!expected||!/^[0-9a-f]{24}$/.test(expected.id))throw Error('Invalid transfer identity');
   const meta=await get(expected.id);
   if(!validCheckpoint(meta,Date.now()))throw Error('Staging checkpoint is malformed, expired or missing');
   for(const key of ['peer','room','name','size'])if(meta[key]!==expected[key])throw Error('Staging checkpoint does not match the original peer and file');
   const dir=await directory(false),handle=await dir.getFileHandle(meta.id+'.part'),file=await handle.getFile();
   if(file.size!==meta.bytes||!Number.isSafeInteger(meta.bytes)||meta.bytes<=0||meta.bytes>meta.size)throw Error('Staged prefix length does not match committed checkpoint');
   let crc=0xffffffff;
   for(let offset=0;offset<file.size;offset+=CHUNK)crc=crcChunk(crc,await file.slice(offset,Math.min(file.size,offset+CHUNK)).arrayBuffer());
   if(crc!==meta.crc)throw Error('Staged prefix failed its integrity check');
   const stage={meta,handle,writer:await openWriter(handle,meta.bytes),offset:meta.bytes,committed:meta.bytes,crc,pending:0,step:DEFAULT_STEP,closed:false};
   return stage;
  }
  async function publish(stage,targetHandle){
   if(!stage||stage.closed||!targetHandle?.createWritable)throw Error('A live staged transfer and explicit destination are required');
   if(stage.offset!==stage.meta.size)throw Error('Cannot publish an incomplete staged file');
   await flush(stage);const source=await stage.handle.getFile();if(source.size!==stage.meta.size)throw Error('Staged file length verification failed');
   let verifiedCrc=0xffffffff;for(let offset=0;offset<source.size;offset+=CHUNK)verifiedCrc=crcChunk(verifiedCrc,await source.slice(offset,Math.min(source.size,offset+CHUNK)).arrayBuffer());
   if(verifiedCrc!==stage.crc)throw Error('Staged file failed its final integrity check');
   const writer=await targetHandle.createWritable();
   try{for(let offset=0;offset<source.size;offset+=CHUNK)await writer.write(await source.slice(offset,Math.min(source.size,offset+CHUNK)).arrayBuffer());await writer.close();}
   catch(e){try{await writer.abort();}catch{}throw e;}
   try{await discard(stage);}catch{
    // Destination close is the publication commit point. Cleanup failure must not
    // turn a successfully saved file into a failed transfer with no receipt ACK.
    stage.closed=true;stage.writer=null;await removePartial(stage.meta.id);try{await removeMeta(stage.meta.id);}catch{}
   }
   return {bytes:source.size,crc:hex(stage.crc)};
  }
  async function discard(stage){
   if(!stage||stage.closed)return;stage.closed=true;
   if(stage.writer){try{await stage.writer.abort();}catch{}stage.writer=null;}
   try{const dir=await directory(false);await dir.removeEntry(stage.meta.id+'.part');}catch{}
   await removeMeta(stage.meta.id);
  }
  function validCheckpoint(row,now){
   return valid(row)&&Number.isSafeInteger(row.bytes)&&row.bytes>=0&&row.bytes<=row.size&&
    Number.isInteger(row.crc)&&row.crc>=0&&row.crc<=0xffffffff&&
    Number.isFinite(row.created)&&Number.isFinite(row.updated)&&Number.isFinite(row.expires)&&row.expires>now;
  }
  async function list(){
   const all=await transaction(db,'readonly',(s,done)=>{const q=s.getAll();q.onsuccess=()=>done(q.result||[]);});
   const now=Date.now(),validRows=all.filter(row=>validCheckpoint(row,now));
   for(const row of all)if(!validRows.includes(row)){
    if(row&&typeof row.id==='string'&&/^[0-9a-f]{24}$/.test(row.id)){try{const dir=await directory(false);await dir.removeEntry(row.id+'.part');}catch{}}
    await removeMeta(row?.id);
   }
   // A crash can leave an OPFS partial before its IndexedDB row is written.
   // Sweep only old, unindexed files so a concurrently-created stage gets a grace period.
   try{
    const dir=await directory(false),known=new Set(validRows.map(row=>row.id));
    const grace=Number.isFinite(env.__stagingOrphanGraceMs)?Math.max(0,env.__stagingOrphanGraceMs):TTL;
    let scanned=0;const entries=dir.entries()[Symbol.asyncIterator]();
    // A for-await loop pulls one extra item before its body can enforce the cap.
    // Drive the iterator manually so even the directory read itself is bounded.
    try{
     while(scanned<MAX_ORPHAN_SCAN){
      const next=await entries.next();if(next.done)break;
      scanned++;const [name,handle]=next.value;
      if(handle.kind!=='file'||!name.endsWith('.part'))continue;
      const id=name.slice(0,-5);if(known.has(id))continue;
      try{const file=await handle.getFile();if(Number.isFinite(file.lastModified)&&now-file.lastModified>=grace)await dir.removeEntry(name);}catch{}
     }
    }finally{
     // Release the directory iterator when the safety budget stops the scan early.
     try{await entries.return?.();}catch{}
    }
   }catch{}
   return validRows.filter(row=>row.bytes>0).map(({id,peer,room,name,size,bytes,crc,expires,updated})=>({id,peer,room,name,size,bytes,crc,expires,updated}));
  }
  return {create,append,flush,resume,publish,discard,list,persist,estimate,crcHex:hex};
 }
 globalThis.DeviceBridgeStaging={createAPI};
})();
