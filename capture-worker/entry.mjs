import { DurableObject } from 'cloudflare:workers';
import worker from './worker.mjs';
import { InboxStore } from './storage.mjs';
export class PrivateCaptureInbox extends DurableObject{
 constructor(ctx,env){super(ctx,env);this.store=new InboxStore(ctx.storage.sql,fn=>ctx.storage.transactionSync(fn));}
 async resetAlarm(){const next=this.store.nextExpiry();if(next==null)await this.ctx.storage.deleteAlarm();else await this.ctx.storage.setAlarm(next);}
 async create(item){const result=this.store.create(item);await this.resetAlarm();return result;}
 async list(){return this.store.list();}
 async read(id){return this.store.read(id);}
 async ack(id){this.store.ack(id);await this.resetAlarm();}
 async alarm(){this.store.purge();await this.resetAlarm();}
}
export default worker;
