---
name: proxmox-node-inventory
description: Use when listing Proxmox VE nodes, cluster members, VMs or LXC guests from decoded /api2/json/nodes or /api2/json/cluster/resources JSON. Produces a read-only inventory of node names, guest vmid/name/status/type, and node and guest placement via pve_inventory.build_inventory. Never contacts a host, never reads tokens or config, and never starts, stops, deletes, migrates or snapshots anything.
---

# Proxmox node and guest inventory

## When to use
- The user asks what nodes or guests exist in their Proxmox cluster.
- The user has a saved or pasted JSON response from `/api2/json/nodes` and/or `/api2/json/cluster/resources`.

## Inputs
- A decoded JSON object for `/api2/json/nodes` (`{"data": [...]}`).
- A decoded JSON object for `/api2/json/cluster/resources` (`{"data": [...]}`).
- Both must be supplied by the user or caller. This skill does not fetch them.

## Steps
1. Confirm both payloads are available as JSON files or dicts. If not, ask the user to export them (read-only GET requests) and stop.
2. Run the normalizer from the project root:
   `python3 pve_inventory.py NODES_JSON RESOURCES_JSON`
   or import it: `build_inventory(nodes_payload, resources_payload)`.
3. Report `nodes` (name, status) and `guests` (vmid, name, type, status, node) from the result, plus `counts`.

## Output
- Nodes sorted by name; guests sorted by node then vmid; only `qemu` and `lxc` guests are listed.
- Status values are lowercased; missing values become `unknown`.

## Out of scope
- Any network call to a Proxmox host.
- Reading API tokens, credentials or config files.
- Write operations: start, stop, delete, migrate, snapshot.
