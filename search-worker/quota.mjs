// SQLite counter: one durable object per UTC billing month.
// A single conditional statement atomically reserves a credit.
export function initQuota(sql){
 sql.exec('CREATE TABLE IF NOT EXISTS usage (id INTEGER PRIMARY KEY CHECK (id=1), reserved INTEGER NOT NULL)');
 sql.exec('INSERT OR IGNORE INTO usage (id,reserved) VALUES (1,0)');
}
export function reserveCredit(sql,cap){
 if(!Number.isInteger(cap)||cap<1||cap>1000)return false;
 return sql.exec('UPDATE usage SET reserved=reserved+1 WHERE id=1 AND reserved<? RETURNING reserved',cap).toArray().length===1;
}
