# proxmox-homelab-skills

Read-only Proxmox VE inventory and health skills, plus a stdlib normalizer
(`pve_inventory.py`) for decoded API JSON.

## Contents
- `skills/proxmox-node-inventory/SKILL.md`: list nodes and guests.
- `skills/proxmox-node-health/SKILL.md`: node CPU, memory and storage usage.
- `skills/proxmox-guest-status/SKILL.md`: guest (qemu/lxc) status and memory flags.
- `pve_inventory.py`: `summarize_nodes`, `summarize_guests`, `summarize_storage`, `build_inventory`, and a CLI.
- `tests/`: unittest suite using fixtures only.

## Inputs
Decoded JSON from `GET /api2/json/nodes` and `GET /api2/json/cluster/resources`,
supplied by the caller as files or dicts.

## Flags
- Guest memory usage strictly above 90%.
- Storage pools and node root disks strictly above 85%.

## Out of scope (not implemented)
- Write operations: start, stop, delete, migrate, snapshot.
- Any network access to a Proxmox host.
- Reading API tokens, credentials or config files.

## Run tests
```
python3 -m unittest discover -s tests -v
```

## CLI
```
python3 pve_inventory.py NODES_JSON RESOURCES_JSON
```
