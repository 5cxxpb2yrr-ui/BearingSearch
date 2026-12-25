import { CAPTURE_TTL,CAPTURE_COUNT } from './worker.mjs';
// SQLite stores bounded base64 chunks, avoiding per-row limits. The entire
// pending queue is capped at ten records and every access purges expired data.
export class InboxStore{
 constructor(sql,transaction,now=()=>Date.now()){this.sql=sql;this.transaction=transaction;this.now=now;
  sql.exec('CREATE TABLE IF NOT EXISTS capture (id TEXT PRIMARY KEY, createdAt INTEGER, expiresAt INTEGER, sourceUrl TEXT, mimeType TEXT, size INTEGER)');
  sql.exec('CREATE TABLE IF NOT EXISTS chunks (id TEXT, idx INTEGER, data TEXT, PRIMARY KEY(id,idx))');
 }
 purge(){const now=this.now();this.transaction(()=>{this.sql.exec('DELETE FROM chunks WHERE id IN (SELECT id FROM capture WHERE expiresAt<=?)',now);this.sql.exec('DELETE FROM capture WHERE expiresAt<=?',now);});}
 create(item){this.purge();return this.transaction(()=>{
  if(this.sql.exec('SELECT count(*) AS n FROM capture').one().n>=CAPTURE_COUNT)return null;
  const id=crypto.randomUUID(),createdAt=this.now(),expiresAt=createdAt+CAPTURE_TTL;
  this.sql.exec('INSERT INTO capture VALUES (?,?,?,?,?,?)',id,createdAt,expiresAt,item.sourceUrl,item.mimeType,item.size);
  for(let offset=0,idx=0;offset<item.imageBase64.length;offset+=65536,idx++)this.sql.exec('INSERT INTO chunks VALUES (?,?,?)',id,idx,item.imageBase64.slice(offset,offset+65536));
  return {id,expiresAt};
 });}
 list(){this.purge();return this.sql.exec('SELECT * FROM capture ORDER BY createdAt DESC,id').toArray();}
 read(id){this.purge();const item=this.sql.exec('SELECT * FROM capture WHERE id=?',id).toArray()[0];if(!item)return null;
  const imageBase64=this.sql.exec('SELECT data FROM chunks WHERE id=? ORDER BY idx',id).toArray().map(x=>x.data).join('');return {...item,imageBase64};
 }
 ack(id){this.purge();this.transaction(()=>{this.sql.exec('DELETE FROM chunks WHERE id=?',id);this.sql.exec('DELETE FROM capture WHERE id=?',id);});}
 nextExpiry(){return this.sql.exec('SELECT min(expiresAt) AS next FROM capture').one().next;}
}
