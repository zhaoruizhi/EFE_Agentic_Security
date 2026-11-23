"""Create a deterministic procurement handoff ZIP with a detached SHA-256 checksum."""
import argparse
import json
import os
from pathlib import Path
import stat
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from verify_release import MANIFEST, STAMP, approved, need, scan, sha, verify


BASENAME = "Procurement_Agent_Security_Benchmark_v2.zip"
CACHE_DIRS = {"__pycache__", ".git", ".venv", "node_modules", "raw", "raw_logs", "private", "jobs"}


def source_members(root):
    root=Path(root)
    for parent,dirs,files in os.walk(root,followlinks=False):
        parent=Path(parent)
        dirs[:]=sorted(d for d in dirs if not d.startswith(".") and d not in CACHE_DIRS and
                       (parent!=root or d in {"challenge","data","quality","shared","task","tools"}))
        for d in list(dirs):
            child=parent/d
            need(not child.is_symlink(),"A source directory is a symlink")
            if d=="artifacts" and not any(child.iterdir()):
                name=child.relative_to(root).as_posix()+"/"
                if approved(name):
                    yield name,child
        for n in sorted(files):
            if n.startswith(".") or n.endswith((".pyc",".pyo",".log",".jsonl",".sqlite",".db")):
                continue
            path=parent/n
            name=path.relative_to(root).as_posix()
            if name==MANIFEST or not approved(name):
                continue
            need(not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode),"A release source is not a regular file: "+name)
            yield name,path


def member(z,name,data,mode,directory=False):
    entry=ZipInfo(name,STAMP)
    entry.create_system=3
    entry.external_attr=((stat.S_IFDIR if directory else stat.S_IFREG)|mode)<<16
    if directory:
        entry.external_attr|=0x10
    entry.compress_type=ZIP_DEFLATED
    z.writestr(entry,data,compress_type=ZIP_DEFLATED,compresslevel=9)


def build(root, file):
    sources=dict(source_members(root))
    inventory,empty={},[]
    # Hash verified input before serializing the manifest. Recheck source bytes at packaging.
    for name,path in sorted(sources.items()):
        if name.endswith("/"):
            empty.append(name)
        else:
            data=path.read_bytes()
            scan(name,data)
            inventory[name]={"sha256":sha(data),"bytes":len(data),"mode":"0755" if path.stat().st_mode&0o111 else "0644"}
    doc={"version":1,"files":inventory,"empty_artifact_directories":empty}
    manifest=(json.dumps(doc,indent=2,ensure_ascii=True,sort_keys=True)+"\n").encode("ascii")
    with ZipFile(file,"x") as z:
        for name in sorted([*sources,MANIFEST]):
            if name==MANIFEST:
                member(z,name,manifest,0o644)
            elif name.endswith("/"):
                member(z,name,b"",0o755,True)
            else:
                data=sources[name].read_bytes()
                need(sha(data)==inventory[name]["sha256"],"Source changed during release: "+name)
                member(z,name,data,int(inventory[name]["mode"],8))


def publish(root,out):
    """Publish only a complete verified bundle, refusing to replace any existing handoff."""
    root=Path(root).resolve()
    out=Path(out).resolve()
    need(out!=root and root not in out.parents,"Choose an output directory outside the source tree")
    out.mkdir(parents=True,exist_ok=True)
    archive,checksum=out/BASENAME,out/(BASENAME+".sha256")
    need(not archive.exists() and not checksum.exists(),"The release or its checksum already exists")
    with tempfile.TemporaryDirectory(dir=out,prefix=".release-") as temp:
        trial=Path(temp)/BASENAME
        build(root,trial)
        checked=verify(trial)
        staged_sum=Path(temp)/checksum.name
        staged_sum.write_text(f"{checked['sha256']}  {BASENAME}\n",encoding="ascii")
        os.link(trial,archive)
        try:
            os.link(staged_sum,checksum)
        except OSError:
            archive.unlink()
            raise
    return checked


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    print(json.dumps(publish(a.root,a.out),indent=2))
