import gzip,importlib.util,json,subprocess
from pathlib import Path
from unittest.mock import patch
import pytest
spec=importlib.util.spec_from_file_location('archive_runtime_logs',Path(__file__).parents[1]/'scripts/archive_runtime_logs.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def test_archive_preserves_all_lines_without_messages(tmp_path):
    text='\n'.join('2026-11-19T18:00:00Z ERROR ValueError private-marker '+str(n) for n in range(5002))
    with patch.object(module.subprocess,'run',return_value=subprocess.CompletedProcess([],0,text,'')) as call:
        result=module.archive('a'*64,tmp_path)
    assert result['lines']==5002
    content=gzip.open(tmp_path/result['file'],'rt').read()
    assert 'private-marker' not in content and 'ValueError' in content
    assert len(content.splitlines())==5003
    assert '--tail' not in call.call_args.args[0]

def test_capture_failure_prevents_success_archive(tmp_path):
    with patch.object(module.subprocess,'run',return_value=subprocess.CompletedProcess([],1,'','private-marker')):
        with pytest.raises(RuntimeError):module.archive('b'*64,tmp_path)
    assert not list(tmp_path.iterdir())

def test_retention_only_removes_own_snapshots(tmp_path):
    unrelated=tmp_path/'incident-preserved.jsonl.gz';unrelated.write_bytes(b'keep')
    for n in range(9):(tmp_path/('20261119T18000000000'+str(n)+'Z-'+'a'*12+'.jsonl.gz')).write_bytes(b'fixture')
    with patch.object(module.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'','')):
        module.archive('b'*64,tmp_path)
    assert unrelated.read_bytes()==b'keep'
    assert len(list(tmp_path.glob('*.jsonl.gz')))==9
