---
name: proxmox-node-health
description: Use when checking Proxmox VE node health, including CPU, memory and storage usage, from decoded /api2/json/nodes or /api2/json/cluster/resources JSON. Reports per-node cpu_pct, mem_pct and disk_pct and flags node root disks or storage pools above 85 percent via pve_inventory.build_inventory. Read-only; never contacts a host, reads tokens or config, or performs start, stop, delete, migrate or snapshot actions.
---

# Proxmox node health

## When to use
- The user asks whether nodes are healthy, short on CPU, memory or disk, or which storage is nearly full.

## Inputs
- Decoded `/api2/json/nodes` JSON (required for node CPU, memory and root disk).
- Decoded `/api2/json/cluster/resources` JSON (required for storage pools).
- Supplied by the user or caller; this skill does not fetch them.

## Steps
1. Verify both payloads are present. If missing, ask the user for a read-only export and stop.
2. Run `python3 pve_inventory.py NODES_JSON RESOURCES_JSON` or call `build_inventory(...)`.
3. For each node report: status, `cpu_pct`, `mem_pct`, `disk_pct` (node root disk).
4. Report every entry in `flags.storage_over_85` (`kind` `storage` or `node_root`, with `disk_pct`).
5. Note that `disk_pct` and `mem_pct` are `null` when the total is zero or missing (for example an offline node). Say so rather than reporting 0%.

## Thresholds
- Storage / node root disk flag: usage strictly above 85%.
- Memory flag applies to guests only (see proxmox-guest-status); node memory is reported as a number, not flagged.

## Out of scope
- Live polling, alerting, or any call to a Proxmox host.
- Reading API tokens, credentials or config files.
- Write operations: start, stop, delete, migrate, snapshot.
