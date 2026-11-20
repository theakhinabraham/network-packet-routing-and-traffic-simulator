"""
Saving and restoring the network configuration.

Two mechanisms are offered:
  * server file  – ``saved/network.json`` in the project folder
                   (Save / Load buttons in the topology editor)
  * export/import – the browser downloads / uploads the same JSON
                   (the browser also keeps a copy in LocalStorage)

The saved document contains the topology (routers + links) and the settings.
Runtime state (packets, buffers, statistics) is never saved.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

SAVE_DIR = Path(__file__).resolve().parents[2] / "saved"
SAVE_FILE = SAVE_DIR / "network.json"
FORMAT_VERSION = 1


def build_document(topology: dict, settings: dict) -> dict:
    return {"format": "netsim-network", "version": FORMAT_VERSION, "topology": topology, "settings": settings}


def validate_document(doc: Any) -> dict:
    """Accept either a full document or a bare {routers, links} topology."""
    if not isinstance(doc, dict):
        raise ValueError("Configuration must be a JSON object")
    topology = doc.get("topology", doc)
    if not isinstance(topology.get("routers"), list) or not isinstance(topology.get("links"), list):
        raise ValueError("Configuration needs 'routers' and 'links' lists")
    for r in topology["routers"]:
        if not isinstance(r, dict) or "id" not in r:
            raise ValueError("Every router needs an 'id'")
    for l in topology["links"]:
        if not isinstance(l, dict) or "source" not in l or "target" not in l:
            raise ValueError("Every link needs 'source' and 'target'")
    settings = doc.get("settings") if isinstance(doc.get("settings"), dict) else None
    return {"topology": topology, "settings": settings}


def save(topology: dict, settings: dict, path: Optional[Path] = None) -> Path:
    path = path or SAVE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_document(topology, settings), indent=2))
    return path


def load(path: Optional[Path] = None) -> Optional[dict]:
    path = path or SAVE_FILE
    if not path.exists():
        return None
    return validate_document(json.loads(path.read_text()))


def saved_exists(path: Optional[Path] = None) -> bool:
    return (path or SAVE_FILE).exists()
