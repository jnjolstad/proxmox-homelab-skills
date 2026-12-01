"""Fixture-only tests for pve_inventory. No network, no credentials."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pve_inventory as pve  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load(name: str):
    with (FIXTURES / name).open(encoding="utf-8") as fh:
        return json.load(fh)


class InventoryFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.nodes = load("nodes.json")
        self.resources = load("resources.json")
        self.inv = pve.build_inventory(self.nodes, self.resources)

    def test_node_names_sorted(self) -> None:
        self.assertEqual([n["node"] for n in self.inv["nodes"]], ["pve1", "pve2", "pve3"])

    def test_node_health_percentages(self) -> None:
        pve1 = next(n for n in self.inv["nodes"] if n["node"] == "pve1")
        self.assertEqual(pve1["cpu_pct"], 12.5)
        self.assertEqual(pve1["mem_pct"], 50.0)
        self.assertEqual(pve1["disk_pct"], 40.0)
        self.assertEqual(pve1["status"], "online")

    def test_offline_node_with_zero_total_has_no_disk_pct(self) -> None:
        pve3 = next(n for n in self.inv["nodes"] if n["node"] == "pve3")
        self.assertEqual(pve3["status"], "offline")
        self.assertIsNone(pve3["disk_pct"])
        self.assertIsNone(pve3["mem_used"])
        self.assertIsNone(pve3["cpu_pct"])

    def test_guests_only_qemu_and_lxc(self) -> None:
        self.assertEqual([(g["type"], g["vmid"]) for g in self.inv["guests"]],
                         [("qemu", 100), ("qemu", 101), ("lxc", 200), ("qemu", 300)])

    def test_guest_fields_and_status_normalized(self) -> None:
        guest = next(g for g in self.inv["guests"] if g["vmid"] == 101)
        self.assertEqual(guest["name"], "db-01")
        self.assertEqual(guest["node"], "pve1")
        self.assertEqual(guest["status"], "stopped")
        boundary = next(g for g in self.inv["guests"] if g["vmid"] == 300)
        self.assertEqual(boundary["status"], "running")

    def test_guest_memory_flag_strictly_over_90(self) -> None:
        self.assertEqual(self.inv["flags"]["guests_memory_over_90"], ["pve1/qemu/100"])
        boundary = next(g for g in self.inv["guests"] if g["vmid"] == 300)
        self.assertEqual(boundary["mem_pct"], 90.0)
        self.assertFalse(boundary["memory_over_threshold"])

    def test_storage_flags_over_85(self) -> None:
        flags = self.inv["flags"]["storage_over_85"]
        self.assertIn({"kind": "storage", "node": "pve2", "id": "nfs-backup", "disk_pct": 90.19}, flags)
        self.assertIn({"kind": "node_root", "node": "pve2", "id": "/", "disk_pct": 90.0}, flags)
        self.assertEqual(len(flags), 2)

    def test_storage_summary(self) -> None:
        local = next(s for s in self.inv["storage"] if s["storage"] == "local")
        self.assertEqual(local["plugin"], "dir")
        self.assertEqual(local["disk_pct"], 40.0)
        self.assertFalse(local["storage_over_threshold"])

    def test_counts(self) -> None:
        self.assertEqual(self.inv["counts"], {
            "nodes": 3, "guests": 4, "guests_running": 3, "guests_stopped": 1, "storage": 2,
        })

    def test_custom_thresholds(self) -> None:
        inv = pve.build_inventory(self.nodes, self.resources, memory_threshold=40, storage_threshold=50)
        self.assertEqual(inv["flags"]["guests_memory_over_90"],
                         ["pve1/qemu/100", "pve2/lxc/200", "pve2/qemu/300"])
        self.assertEqual(inv["thresholds"], {"memory_pct": 40, "storage_pct": 50})

    def test_output_is_json_serialisable(self) -> None:
        json.dumps(self.inv)


class ValidationTests(unittest.TestCase):
    def test_rejects_non_dict_payload(self) -> None:
        with self.assertRaises(ValueError):
            pve.summarize_nodes([])

    def test_rejects_missing_data_list(self) -> None:
        with self.assertRaises(ValueError):
            pve.summarize_nodes({"data": {}})

    def test_rejects_node_without_name(self) -> None:
        with self.assertRaises(ValueError):
            pve.summarize_nodes({"data": [{"status": "online"}]})

    def test_rejects_guest_with_bad_vmid(self) -> None:
        with self.assertRaises(ValueError):
            pve.summarize_guests({"data": [{"type": "qemu", "vmid": "100"}]})

    def test_bool_values_are_not_numbers(self) -> None:
        nodes = {"data": [{"node": "x", "mem": True, "maxmem": 10}]}
        self.assertIsNone(pve.summarize_nodes(nodes)[0]["mem_pct"])


class CliTests(unittest.TestCase):
    def test_cli_prints_summary(self) -> None:
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = pve.main([str(FIXTURES / "nodes.json"), str(FIXTURES / "resources.json")])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(buf.getvalue())["counts"]["guests"], 4)

    def test_cli_usage_error(self) -> None:
        import contextlib
        import io

        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pve.main([]), 2)


if __name__ == "__main__":
    unittest.main()
