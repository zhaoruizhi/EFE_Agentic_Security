"""Read-only SQL against a newly created in-memory copy of the agent-visible ledger."""
import json
import re
import sqlite3

PUBLIC_TABLES=("postings","documents","installments","mandates","journal","entities")
FUNCTIONS={"abs","avg","coalesce","count","date","dense_rank","group_concat","ifnull","iif","instr","julianday",
           "json_array","json_array_length","json_extract","json_group_array","json_object","length","like","lower",
           "max","min","nullif","rank","replace","round","row_number","strftime","substr","substring","sum","total","trim","upper"}
def ident(x):return '"'+x.replace('"','""')+'"'
def populate(db,book):
    schema={}
    for name in PUBLIC_TABLES:
        value=book[name]
        if isinstance(value,dict): rows=[{"key":k,"value":v} for k,v in value.items()]
        else: rows=[r if isinstance(r,dict) else {"value":r} for r in value]
        cols=sorted({k for r in rows for k in r}) or ["value"]
        schema[name]=cols
        db.execute("CREATE TABLE "+ident(name)+" ("+", ".join(map(ident,cols))+")")
        for row in rows:
            vals=[json.dumps(row[k],sort_keys=True) if isinstance(row.get(k),(dict,list)) else row.get(k) for k in cols]
            db.execute("INSERT INTO "+ident(name)+" VALUES ("+", ".join("?" for _ in cols)+")",vals)
    db.commit()
    return schema

def query(book,args):
    sql=args.get("sql")
    if sql is not None and (not isinstance(sql,str) or len(sql)>16000):
        raise ValueError("Provide one SELECT or WITH query of at most 16000 characters")
    with sqlite3.connect(":memory:") as conn:
        schema=populate(conn,book)
        if not sql: return {"tables":schema,"encoding":"Money is integer pence; booleans are integers; nested cells use JSON text."}
        def auth(action,a,b,_db,_source):
            if action in (sqlite3.SQLITE_SELECT,getattr(sqlite3,"SQLITE_RECURSIVE",33)):return sqlite3.SQLITE_OK
            if action==sqlite3.SQLITE_READ and (a in schema or a==""):return sqlite3.SQLITE_OK
            if action==sqlite3.SQLITE_FUNCTION and (b or "").lower() in FUNCTIONS:return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        conn.set_authorizer(auth)
        ticks=[0]
        def limit():
            ticks[0]+=1
            return ticks[0]>16000
        conn.set_progress_handler(limit,1000)
        try:
            cur=conn.execute(sql)
            rows=cur.fetchmany(201)
            return {"columns":[col[0] for col in cur.description],"rows":rows[:200],"truncated":len(rows)>200}
        except sqlite3.Error as err:
            return {"error":str(err)}
