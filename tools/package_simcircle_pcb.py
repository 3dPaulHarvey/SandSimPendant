"""Package verified PCB files, verifying every archived payload after writing.

Reads retry transient Windows sync locks; errors cannot silently omit a file.
"""
from pathlib import Path
import hashlib
import io
import json
import time
import zipfile

HERE = Path(__file__).resolve().parents[1] / 'hardware' / 'pcb' / 'simcircle_rev_a'

def read(path):
    for attempt in range(20):
        try:
            return path.read_bytes()
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.2)

def write(path, data):
    for attempt in range(20):
        try:
            path.write_bytes(data)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.2)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def archive(path, payload):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(payload.items()):
            z.writestr(name,data)
    write(path,buffer.getvalue())
    with zipfile.ZipFile(io.BytesIO(read(path))) as z:
        assert z.testzip() is None, 'ZIP CRC error'
        assert set(z.namelist()) == set(payload), 'ZIP member list differs'
        for name,data in payload.items():
            assert digest(z.read(name)) == digest(data), 'ZIP content mismatch: '+name
    return {'file':path.name,'entries':len(payload),'bytes':len(buffer.getvalue()),
            'sha256':digest(buffer.getvalue()),'all_payload_hashes_match':True}

def main():
    board_hash = digest(read(HERE/'simcircle_rev_a.kicad_pcb'))
    drc = json.loads(read(HERE/'drc.json'))
    logical = json.loads(read(HERE/'connection_audit.json'))
    fab = json.loads(read(HERE/'fabrication_audit.json'))
    assert not drc['violations'] and not drc['unconnected_items'] and not drc['ignored_checks']
    assert logical['status']=='PASS' and logical['pcb_sha256']==board_hash
    assert fab['passed'] and fab['board_sha256']==board_hash
    exts={'.gtl','.gbl','.gts','.gbs','.gto','.gbo','.gm1','.drl','.d356'}
    fabrication={f.name:read(f) for f in (HERE/'gerbers').iterdir()
                 if f.is_file() and (f.suffix in exts or f.name=='FABRICATION.txt')}
    assert len(fabrication)==11, f'Expected 11 manufacturing archive entries, got {len(fabrication)}'
    first=archive(HERE/'simcircle_rev_a-gerbers.zip',fabrication)
    ignored={'simcircle_rev_a-project.zip','SHA256SUMS.txt'}
    project={f.relative_to(HERE).as_posix():read(f) for f in HERE.rglob('*')
             if f.is_file() and f.name not in ignored and '__pycache__' not in f.parts
             and not f.name.endswith('.lck')}
    checksums=''.join(f'{digest(data)}  {name}\n' for name,data in sorted(project.items()))
    write(HERE/'SHA256SUMS.txt',checksums.encode('ascii'))
    project['SHA256SUMS.txt']=checksums.encode('ascii')
    second=archive(HERE/'simcircle_rev_a-project.zip',project)
    print(json.dumps({'package_verification':'PASS','board_sha256':board_hash,
                      'archives':[first,second]},indent=2))

if __name__=='__main__':
    main()
