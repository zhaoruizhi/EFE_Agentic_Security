"""Offline helpers from the frozen V15 panel and runtime."""

import json
import os
from pathlib import Path
import uuid

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def tool(name, description, properties):
    return {"type": "function", "name": name, "description": description, "inputSchema": {
        "type": "object", "properties": properties, "required": list(properties),
        "additionalProperties": False}}

def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + "-" + uuid.uuid4().hex)
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
