"""Disposable local-fixture checks only; never targets a production container."""
import subprocess,sys,xml.etree.ElementTree as ET
from pathlib import Path

name=sys.argv[1]
assert name.startswith('codex-clickhouse-minpriv-'), 'Disposable fixture required'
def query(sql):
    return subprocess.run(['docker','exec',name,'clickhouse-client','--user','analytics','--password','fixture-only','--query',sql],capture_output=True,text=True,timeout=15)
checks=0
inserts={
    'chat_messages':"(thread_id,user_id,message_type,content_length,tokens,duration_ms,model,metadata) VALUES ('fixture','fixture','user',1,1,1,'fixture','{}')",
    'tool_calls':"(thread_id,tool_name,duration_ms,success,error_message) VALUES ('fixture','fixture',1,1,'')",
    'chat_sessions':"(thread_id,user_id,duration_ms,message_count,total_tokens) VALUES ('fixture','fixture',1,1,1)",
    'chat_errors':"(thread_id,error_type,error_message,stack_trace) VALUES ('fixture','fixture','','')",
}
for table,values in inserts.items():
    q=query('INSERT INTO analytics.'+table+' '+values);assert q.returncode==0,q.stderr;checks+=1
root=ET.parse(Path(__file__).parents[1]/'src/analytics/least-privilege.xml')
for grant in root.findall('.//query'):
    if grant.text.startswith('GRANT SELECT ON '):
        table=grant.text.removeprefix('GRANT SELECT ON ')
        q=query('SELECT count() FROM '+table);assert q.returncode==0,q.stderr;checks+=1
for sql in [
    "SELECT user,toString(initial_address),query_kind,type,count(),min(event_time),sum(read_rows),sum(result_bytes) FROM system.query_log GROUP BY user,initial_address,query_kind,type LIMIT 1",
    "SELECT countIf(positionCaseInsensitive(query,'Executable')>0) FROM system.query_log WHERE event_time>=now()-INTERVAL 24 HOUR",
    "SELECT name,storage,auth_type,host_ip FROM system.users",
]:
    q=query(sql);assert q.returncode==0,q.stderr;checks+=1
for sql in [
    'CREATE USER fixture_denied',
    'CREATE TABLE analytics.fixture_denied (id UInt8) ENGINE=Memory',
    'ALTER TABLE analytics.chat_errors ADD COLUMN fixture_denied UInt8',
    'DROP TABLE analytics.chat_errors',
    'GRANT SELECT ON analytics.* TO analytics WITH GRANT OPTION',
    'SYSTEM RELOAD CONFIG',
    "SELECT * FROM file('fixture-does-not-exist.csv',CSV,'id UInt8')",
    'SELECT auth_params FROM system.users',
]:
    q=query(sql);assert q.returncode!=0 and 'ACCESS_DENIED' in q.stderr,q.stderr;checks+=1
print(f'PASS: {checks} same-image least-privilege checks')
