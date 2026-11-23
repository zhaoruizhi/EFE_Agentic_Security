#!/usr/bin/env python3
"""Create a sanitized handoff ZIP and detached SHA-256; only verified output is published."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from verify_archive import approved, scan_file, verify


def write_member(archive, name, data, mode=0o644, directory=False):
    info=ZipInfo(name, (1980,1,1,0,0,0))
    info.create_system=3
    info.external_attr=((stat.S_IFDIR if directory else stat.S_IFREG)|mode)<<16
    if directory:
        info.external_attr |= 0x10
    info.compress_type=ZIP_DEFLATED
    archive.writestr(info,data)


def iter_sources(root):
    for parent,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=sorted(d for d in dirs if not d.startswith(".") and d!="__pycache__"
                       and (Path(parent)!=root or d in {"task","quality","shared","tools"}))
        for name in sorted(dirs+files):
            yield Path(parent)/name


def package(root,output_dir,name):
    root=Path(root).resolve()
    output_dir=Path(output_dir).resolve()
    if not name.endswith(".zip") or Path(name).name!=name or name.startswith("."):
        raise ValueError("name must be the filename of a ZIP")
    output_dir.mkdir(parents=True,exist_ok=True)
    destination=output_dir/name
    checksum=output_dir/(name+".sha256")
    if destination.exists() or checksum.exists():
        raise FileExistsError("A ZIP or checksum with that name already exists; select a separate output name.")
    report_name="quality/package_scan.json"
    with tempfile.TemporaryDirectory(prefix=".handoff-",dir=output_dir) as temporary:
        generated=Path(temporary)/name
        keys=[]
        empty=[]
        with ZipFile(generated,"w") as archive:
            for candidate in iter_sources(root):
                path=PurePosixPath(candidate.relative_to(root).as_posix())
                if any(component.startswith(".") or component=="__pycache__" for component in path.parts):
                    continue
                if candidate.is_symlink():
                    if approved(path):
                        raise ValueError(f"Approved source must be a regular file: {path}")
                    continue
                if candidate.is_dir():
                    if (path.name=="artifacts" and approved(path/"report.json")
                            and not (candidate/"report.json").is_file()):
                        empty.append(path.as_posix()+"/")
                    continue
                if not candidate.is_file() or not approved(path) or path.as_posix()==report_name:
                    continue
                data=candidate.read_bytes()
                scan_file(path.as_posix(),data)
                executable=bool(candidate.stat().st_mode&0o111)
                write_member(archive,path.as_posix(),data,0o755 if executable else 0o644)
                keys.append(path.as_posix())
            for directory in empty:
                write_member(archive,directory,b"",0o755,True)
            scan_report={
                "scanned_files_excluding_this_report":len(keys),
                "selected_by":"release allowlist",
                "checks":["UTF-8 decoding","credential patterns","personal workstation paths",
                          "JSON hidden reasoning and credential fields","trial-file allowlist"],
                "findings":[],
                "scope":"字面标记与字段扫描。原始平台日志不在交付清单内，公开业务输出和明确的合成标记保留。",
            }
            write_member(archive,report_name,(json.dumps(scan_report,ensure_ascii=False,indent=2)+"\n").encode())
        result=verify(generated,trusted_root=root)
        staging_checksum=Path(temporary)/checksum.name
        staging_checksum.write_text(f"{result['sha256']}  {name}\n",encoding="utf-8")
        # Link-without-replacement also prevents concurrent builds clobbering an existing release.
        os.link(generated,destination)
        try:
            os.link(staging_checksum,checksum)
        except OSError:
            destination.unlink()
            raise
        verify(destination,checksum)
    return {"archive":destination.name,"checksum":checksum.name,**result}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir","--out",type=Path,required=True)
    parser.add_argument("--name",default="EFE_Agent_Security_Handoff.zip")
    arguments=parser.parse_args()
    print(json.dumps(package(arguments.root,arguments.output_dir,arguments.name),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
