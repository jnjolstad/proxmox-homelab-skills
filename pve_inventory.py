"""Read-only normalizer for decoded Proxmox VE API JSON.

Inputs are already-decoded dicts shaped like the Proxmox API envelope
``{"data": [...]}`` for:

* ``GET /api2/json/nodes``
* ``GET /api2/json/cluster/resources``

This module never performs network I/O, never reads credentials or config
files, and never issues write operations (start, stop, delete, migrate,
snapshot are out of scope).

Pure standard library, Python 3.10+.
"""

from __future__ import annotations

import json
import sys
from typing import Any

MEMORY_FLAG_THRESHOLD = 90.0  # guests with memory_pct strictly above this are flagged
STORAGE_FLAG_THRESHOLD = 85.0  # storage/node disks with disk_pct strictly above this are flagged

GUEST_TYPES = ("qemu", "lxc")


def _envelope_items(payload: Any, label: str) -> list[dict[str, Any]]:
    """Return the ``data`` list from an API envelope, validating its shape."""
    if not isinstance(payload, dict):
        raise ValueError(f"{label}: expected a decoded JSON object, got {type(payload).__name__}")
    data = payload.get("data")
    if not isinstance(data, list):
        raise ValueError(f"{label}: expected 'data' to be a list")
    items: list[dict[str, Any]] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"{label}: data[{index}] is not an object")
        items.append(item)
    return items


def _number(value: Any) -> float | None:
    """Return value as float if it is a real number (not bool), else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _percent(used: Any, total: Any) -> float | None:
    """Percentage of used/total rounded to 2 dp; None when not computable."""
    used_n = _number(used)
    total_n = _number(total)
    if used_n is None or total_n is None or total_n <= 0:
        return None
    return round(used_n / total_n * 100.0, 2)


def _text(value: Any, default: str = "unknown") -> str:
    if isinstance(value, str) and value.strip():
        return value.strip().lower()
    return default


def summarize_nodes(nodes_payload: Any) -> list[dict[str, Any]]:
    """Normalize ``/nodes`` entries: name, status, cpu, memory, root disk usage."""
    summaries: list[dict[str, Any]] = []
    for item in _envelope_items(nodes_payload, "nodes"):
        name = item.get("node")
        if not isinstance(name, str) or not name:
            raise ValueError("nodes: entry is missing 'node' name")
        cpu = _number(item.get("cpu"))
        summaries.append(
            {
                "node": name,
                "status": _text(item.get("status")),
                "uptime_seconds": _number(item.get("uptime")),
                "cpu_pct": round(cpu * 100.0, 2) if cpu is not None else None,
                "cpu_cores": _number(item.get("maxcpu")),
                "mem_used": _number(item.get("mem")),
                "mem_total": _number(item.get("maxmem")),
                "mem_pct": _percent(item.get("mem"), item.get("maxmem")),
                "disk_used": _number(item.get("disk")),
                "disk_total": _number(item.get("maxdisk")),
                "disk_pct": _percent(item.get("disk"), item.get("maxdisk")),
            }
        )
    summaries.sort(key=lambda s: s["node"])
    return summaries


def summarize_guests(resources_payload: Any) -> list[dict[str, Any]]:
    """Normalize qemu/lxc entries from ``/cluster/resources``."""
    guests: list[dict[str, Any]] = []
    for item in _envelope_items(resources_payload, "cluster/resources"):
        guest_type = _text(item.get("type"), default="")
        if guest_type not in GUEST_TYPES:
            continue
        vmid = item.get("vmid")
        if isinstance(vmid, bool) or not isinstance(vmid, int):
            raise ValueError(f"cluster/resources: {guest_type} entry has invalid vmid {vmid!r}")
        mem_pct = _percent(item.get("mem"), item.get("maxmem"))
        guests.append(
            {
                "vmid": vmid,
                "name": item.get("name") if isinstance(item.get("name"), str) else None,
                "type": guest_type,
                "status": _text(item.get("status")),
                "node": item.get("node") if isinstance(item.get("node"), str) else None,
                "cpu_pct": round(c * 100.0, 2) if (c := _number(item.get("cpu"))) is not None else None,
                "mem_used": _number(item.get("mem")),
                "mem_total": _number(item.get("maxmem")),
                "mem_pct": mem_pct,
                "memory_over_threshold": mem_pct is not None and mem_pct > MEMORY_FLAG_THRESHOLD,
            }
        )
    guests.sort(key=lambda g: (g["node"] or "", g["vmid"]))
    return guests


def summarize_storage(resources_payload: Any) -> list[dict[str, Any]]:
    """Normalize ``storage`` entries from ``/cluster/resources``."""
    storages: list[dict[str, Any]] = []
    for item in _envelope_items(resources_payload, "cluster/resources"):
        if _text(item.get("type"), default="") != "storage":
            continue
        disk_pct = _percent(item.get("disk"), item.get("maxdisk"))
        storages.append(
            {
                "storage": item.get("storage") if isinstance(item.get("storage"), str) else None,
                "node": item.get("node") if isinstance(item.get("node"), str) else None,
                "status": _text(item.get("status")),
                "plugin": _text(item.get("plugintype"), default="unknown"),
                "disk_used": _number(item.get("disk")),
                "disk_total": _number(item.get("maxdisk")),
                "disk_pct": disk_pct,
                "storage_over_threshold": disk_pct is not None and disk_pct > STORAGE_FLAG_THRESHOLD,
            }
        )
    storages.sort(key=lambda s: (s["node"] or "", s["storage"] or ""))
    return storages


def build_inventory(
    nodes_payload: Any,
    resources_payload: Any,
    *,
    memory_threshold: float = MEMORY_FLAG_THRESHOLD,
    storage_threshold: float = STORAGE_FLAG_THRESHOLD,
) -> dict[str, Any]:
    """Combine node and cluster-resource payloads into one normalized summary.

    Flags:
      * ``guests_memory_over_90``: vmids (as ``"<node>/<type>/<vmid>"``) of guests
        whose memory usage percentage is above ``memory_threshold``.
      * ``storage_over_85``: storage pools and node root disks whose usage
        percentage is above ``storage_threshold``.
    """
    nodes = summarize_nodes(nodes_payload)
    guests = summarize_guests(resources_payload)
    storages = summarize_storage(resources_payload)

    guest_flags = []
    for guest in guests:
        mem_pct = guest["mem_pct"]
        guest["memory_over_threshold"] = mem_pct is not None and mem_pct > memory_threshold
        if guest["memory_over_threshold"]:
            guest_flags.append(f"{guest['node']}/{guest['type']}/{guest['vmid']}")

    storage_flags: list[dict[str, Any]] = []
    for storage in storages:
        storage["storage_over_threshold"] = (
            storage["disk_pct"] is not None and storage["disk_pct"] > storage_threshold
        )
        if storage["storage_over_threshold"]:
            storage_flags.append(
                {"kind": "storage", "node": storage["node"], "id": storage["storage"], "disk_pct": storage["disk_pct"]}
            )
    for node in nodes:
        node["storage_over_threshold"] = node["disk_pct"] is not None and node["disk_pct"] > storage_threshold
        if node["storage_over_threshold"]:
            storage_flags.append(
                {"kind": "node_root", "node": node["node"], "id": "/", "disk_pct": node["disk_pct"]}
            )

    return {
        "nodes": nodes,
        "guests": guests,
        "storage": storages,
        "counts": {
            "nodes": len(nodes),
            "guests": len(guests),
            "guests_running": sum(1 for g in guests if g["status"] == "running"),
            "guests_stopped": sum(1 for g in guests if g["status"] == "stopped"),
            "storage": len(storages),
        },
        "flags": {
            "guests_memory_over_90": guest_flags,
            "storage_over_85": storage_flags,
        },
        "thresholds": {"memory_pct": memory_threshold, "storage_pct": storage_threshold},
    }


def main(argv: list[str]) -> int:
    """CLI: ``python3 pve_inventory.py NODES_JSON RESOURCES_JSON``.

    Reads only the two named JSON files and prints the summary. No network.
    """
    if len(argv) != 2:
        print("usage: pve_inventory.py NODES_JSON RESOURCES_JSON", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as fh:
        nodes_payload = json.load(fh)
    with open(argv[1], encoding="utf-8") as fh:
        resources_payload = json.load(fh)
    print(json.dumps(build_inventory(nodes_payload, resources_payload), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
