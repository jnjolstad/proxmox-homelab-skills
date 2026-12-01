---
name: proxmox-guest-status
description: Use when reporting the status of Proxmox VE VMs (qemu) and containers (lxc) from decoded /api2/json/cluster/resources JSON, such as which guests are running, stopped or over 90 percent memory. Lists vmid, name, node, status and memory_pct per guest and flags guests above 90 percent memory via pve_inventory.build_inventory. Read-only; never contacts a host, reads tokens or config, or starts, stops, deletes, migrates or snapshots guests.
---

# Proxmox guest status

## When to use
- The user asks which VMs or containers are running, stopped, or using too much memory.

## Inputs
- Decoded `/api2/json/cluster/resources` JSON (`{"data": [...]}`), supplied by the user or caller. This skill does not fetch it.

## Steps
1. Verify the payload is present. If not, ask for a read-only export and stop.
2. Run `python3 pve_inventory.py NODES_JSON RESOURCES_JSON` (the nodes file is needed for the full summary) or call `build_inventory(nodes, resources)`.
3. Report `counts.guests_running` and `counts.guests_stopped`, then a table of guests: vmid, name, type, node, status, mem_pct.
4. Report `flags.guests_memory_over_90`. Those guests use memory strictly above 90%.
5. Guests with a `null` mem_pct (no max memory reported) are listed as unknown usage; do not treat them as healthy or flagged.

## Notes
- Status is lowercased, so `Running` and `running` are the same.
- Only `qemu` and `lxc` entries are guests; storage and pool entries are ignored here.

## Out of scope
- Any call to a Proxmox host, or live status polling.
- Reading API tokens, credentials or config files.
- Write operations: start, stop, delete, migrate, snapshot. These are not implemented and must not be requested through this skill.
