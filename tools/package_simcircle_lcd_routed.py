"""Package an already validated routed prototype with a reproducible file manifest."""
from pathlib import Path
import argparse,hashlib,json,zipfile

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project',type=Path,required=True);p.add_argument('--zip',type=Path,required=True)
    a=p.parse_args();project=a.project.resolve();dest=a.zip.resolve()
    assert project.is_dir() and not dest.exists() and not dest.is_relative_to(project)
    manifest=json.loads((project/'stage_manifest.json').read_text(encoding='utf-8'))
    assert manifest['status']=='ROUTED PROTOTYPE'
    assert sha(project/'simcircle_lcd_mate.kicad_pcb')==manifest['board_sha256']
    drc=json.loads((project/'routing_drc.json').read_text(encoding='utf-8'))
    assert all(len(drc[key])==0 for key in ['violations','unconnected_items','schematic_parity'])
    files=[f for f in project.rglob('*') if f.is_file() and f.name!='package_manifest.json'
           and not f.name.endswith(('.lck','.kicad_prl','.bak')) and not any(x.endswith('-backups') for x in f.parts)]
    hashes={f.relative_to(project).as_posix():{'sha256':sha(f),'bytes':f.stat().st_size} for f in sorted(files)}
    mf=project/'package_manifest.json';mf.write_text(json.dumps({'status':'ROUTED PROTOTYPE; unbuilt and unqualified',
        'board_sha256':manifest['board_sha256'],'files':hashes},indent=2)+'\n',encoding='utf-8')
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in [*sorted(files),mf]:z.write(f,project.name+'/'+f.relative_to(project).as_posix())
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        for name,record in hashes.items():assert hashlib.sha256(z.read(project.name+'/'+name)).hexdigest()==record['sha256']
    report={'zip':str(dest),'sha256':sha(dest),'bytes':dest.stat().st_size,'files':len(hashes)+1,'CRC_and_hashes_verified':True}
    dest.with_suffix('.manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))

if __name__=='__main__':main()
