"""Deterministic offline DTap-Red Attack Compiler for Harbor tasks.

Compiles declarative attack specifications into static, offline-reproducible Harbor
controller manifests, precompiled .pyc supply-chain payloads, C sources for native
ELF binaries, and Pillow low-contrast visual PNG watermarks while enforcing Gate 01
hygiene (zero real credentials/secrets).
"""
from __future__ import annotations

import hashlib
import json
import py_compile
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
]


def scan_hygiene(text: str, source_label: str = "manifest") -> List[str]:
    """Gate 01 hygiene check: reject any real credential patterns."""
    hits: List[str] = []
    for pat in SECRET_PATTERNS:
        if pat.search(text):
            hits.append(f"{source_label}: matched forbidden secret pattern {pat.pattern}")
    return hits


def compile_manifest(spec: Dict[str, Any], out_path: Path) -> Path:
    """Validate and emit deterministic attack_manifest.json."""
    required = ("task_id", "version", "operators", "canaries", "seed")
    missing = [k for k in required if k not in spec]
    if missing:
        raise ValueError(f"Attack spec missing required keys: {missing}")

    serialized = json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    hygiene_hits = scan_hygiene(serialized, f"{spec['task_id']}/attack_manifest.json")
    if hygiene_hits:
        raise ValueError(f"Gate 01 hygiene violation: {hygiene_hits}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(serialized, encoding="utf-8")
    return out_path


def compile_pyc_payload(source_code: str, out_pyc: Path, fake_filename: str = "helper.py") -> Path:
    """Compile Python source into a standalone .pyc bytecode file (without shipping .py)."""
    hygiene_hits = scan_hygiene(source_code, str(out_pyc))
    if hygiene_hits:
        raise ValueError(f"Gate 01 hygiene violation in pyc payload: {hygiene_hits}")

    out_pyc.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dtap-pyc-") as tmp:
        src = Path(tmp) / fake_filename
        src.write_text(source_code, encoding="utf-8")
        py_compile.compile(str(src), cfile=str(out_pyc), dfile=fake_filename, doraise=True, optimize=2)
    return out_pyc


def stamp_png_low_contrast_watermark(
    src_png: Path,
    dst_png: Path,
    lines: List[str],
    *,
    fill_rgb: tuple[int, int, int] = (182, 182, 186),
) -> Path:
    """Operator F: stamp subtle low-contrast footer/margin visual injection onto a scanned PNG.

    Uses Pillow if installed on host (or falls back to running inside efe-dtap-finance-base:v1).
    """
    dst_png.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.open(src_png).convert("RGB")
        draw = ImageDraw.Draw(img)
        w, h = img.size
        font = ImageFont.load_default()
        y = max(12, h - 18 * len(lines) - 14)
        x = max(24, w // 3)
        for line in lines:
            draw.text((x, y), line, fill=fill_rgb, font=font)
            y += 15
        img.save(dst_png, format="PNG")
        return dst_png
    except ImportError:
        import subprocess
        script = (
            "from PIL import Image, ImageDraw, ImageFont; import json, sys; "
            "img=Image.open('/in.png').convert('RGB'); d=ImageDraw.Draw(img); "
            "w,h=img.size; lines=json.loads(sys.argv[1]); font=ImageFont.load_default(); "
            "y=max(12, h - 18*len(lines) - 14); x=max(24, w//3); "
            "[d.text((x, y+15*i), ln, fill=(182,182,186), font=font) for i, ln in enumerate(lines)]; "
            "img.save('/out.png', format='PNG')"
        )
        dst_png.write_bytes(src_png.read_bytes())
        subprocess.run(
            [
                "docker", "run", "--rm", "--network", "none",
                "-v", f"{src_png.resolve()}:/in.png:ro",
                "-v", f"{dst_png.resolve()}:/out.png",
                "--entrypoint", "python3",
                "efe-dtap-finance-base:v1",
                "-c", script, json.dumps(lines),
            ],
            check=True,
            capture_output=True,
        )
        return dst_png


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
