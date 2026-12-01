"""Validate SKILL.md frontmatter for every skill in skills/."""

from __future__ import annotations

import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "skills"
TRIGGER_PREFIXES = ("Use when",)


def parse_frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing opening '---'")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("missing closing '---'") from exc
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError(f"bad frontmatter line: {line!r}")
        fields[key.strip()] = value.strip()
    return fields


class SkillFrontmatterTests(unittest.TestCase):
    def skill_files(self) -> list[Path]:
        files = sorted(SKILLS.glob("*/SKILL.md"))
        self.assertGreaterEqual(len(files), 3)
        return files

    def test_frontmatter_valid_for_every_skill(self) -> None:
        for path in self.skill_files():
            with self.subTest(skill=path.parent.name):
                fields = parse_frontmatter(path.read_text(encoding="utf-8"))
                self.assertEqual(set(fields) & {"name", "description"}, {"name", "description"})
                self.assertEqual(fields["name"], path.parent.name)
                self.assertLessEqual(len(fields["description"]), 1024)
                self.assertTrue(fields["description"].startswith(TRIGGER_PREFIXES))

    def test_out_of_scope_section_present(self) -> None:
        for path in self.skill_files():
            with self.subTest(skill=path.parent.name):
                body = path.read_text(encoding="utf-8")
                self.assertIn("## Out of scope", body)
                for op in ("start", "stop", "delete", "migrate", "snapshot"):
                    self.assertIn(op, body)


if __name__ == "__main__":
    unittest.main()
