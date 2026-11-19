"""Bounded pre-recreation log metadata; no log messages, chat text or credentials."""
import datetime,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path

def record(line):
    timestamp=line.split(' ',1)[0]
    return {
        'at_utc':timestamp if re.fullmatch(r'\d{4}-\d\d-\d\dT[0-9:.]+Z',timestamp) else None,
        'sha256':hashlib.sha256(line.encode()).hexdigest(),
        'level':next((level for level in ['CRITICAL','ERROR','WARNING','INFO','DEBUG'] if re.search(r'\b'+level+r'\b',line)),None),
        'classes':re.findall(r'\b[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)\b',line)[:5],
        'locations':[{'file':p,'line':int(n)} for p,n in re.findall(r'File "(/app/src/[A-Za-z0-9_./-]+\.py)", line ([0-9]+)',line)][:5],
    }

def archive(container_id,directory):
    if not re.fullmatch(r'[a-f0-9]{12,64}',container_id):raise ValueError('Invalid container ID')
    os.umask(0o077);directory=Path(directory);directory.mkdir(parents=True,mode=0o700,exist_ok=True)
    # Docker log files are capped separately. Fetch without --tail to preserve
    # chronology, and refuse a recreation if this bounded export is incomplete.
    query=subprocess.run(['docker','logs','--timestamps','--since','24h',container_id],capture_output=True,text=True,timeout=25)
    if query.returncode:raise RuntimeError('Docker log capture failed')
    if len(query.stdout)+len(query.stderr)>64*1024*1024:raise RuntimeError('Docker log capture exceeded byte budget')
    timestamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    target=directory/(timestamp+'-'+container_id[:12]+'.jsonl.gz');temporary=target.with_suffix('.next')
    lines=0;encoded_bytes=0
    try:
        with gzip.open(temporary,'wt',encoding='utf-8') as output:
            output.write(json.dumps({'schema':1,'container_id':container_id,'at_utc':timestamp,'coverage':'last 24h of available Docker logs; metadata only'})+'\n')
            for stream in [query.stdout,query.stderr]:
                for line in stream.splitlines():
                    payload=json.dumps(record(line),separators=(',',':'))+'\n';encoded_bytes+=len(payload.encode())
                    if encoded_bytes>20*1024*1024:raise RuntimeError('Log metadata exceeded event budget')
                    output.write(payload);lines+=1
        temporary.chmod(0o600);os.replace(temporary,target)
    finally:
        if temporary.exists():temporary.unlink()
    archives=sorted(directory.glob('*.jsonl.gz'),reverse=True)
    # Only this helper's own generated metadata snapshots are eligible for retention.
    archives=[p for p in archives if re.fullmatch(r'\d{8}T\d{12}Z-[a-f0-9]{12}\.jsonl\.gz',p.name)]
    total=0
    for index,path in enumerate(archives):
        total+=path.stat().st_size
        if index>=8 or total>20*1024*1024:path.unlink()
    return {'file':target.name,'lines':lines,'messages_exported':False,'bytes':target.stat().st_size}

if __name__=='__main__':
    print(json.dumps(archive(sys.argv[1],sys.argv[2])))
