import { DurableObject } from 'cloudflare:workers';
import worker from './worker.mjs';
import { initQuota, reserveCredit } from './quota.mjs';
export class MonthlySearchQuota extends DurableObject {
 constructor(ctx,env){
  super(ctx,env);
  ctx.blockConcurrencyWhile(async()=>initQuota(ctx.storage.sql));
 }
 async reserve(cap){return reserveCredit(this.ctx.storage.sql,cap);}
}
export default worker;
