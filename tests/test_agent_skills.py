"""Every agent tool reads the same skills, so keep them valid for all of them."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".agents" / "skills"
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def frontmatter(path: Path) -> tuple[dict, str]:
    """Parse the two forms the skills use: `key: value` and `key: >-` folded text."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise AssertionError(f"{path}: frontmatter must start on line 1")
    head, _, body = text[4:].partition("\n---\n")
    fields, key, folded = {}, None, []
    for line in head.splitlines():
        match = re.match(r"^([a-z-]+):\s*(.*)$", line)
        if match and not line.startswith(" "):
            if key:
                fields[key] = " ".join(folded)
            key, value = match.groups()
            folded = [] if value in (">-", ">", "|", "") else [value]
        elif key and line.startswith("  "):
            folded.append(line.strip())
    if key:
        fields[key] = " ".join(folded)
    return fields, body


class AgentSkillsTest(unittest.TestCase):
    def skill_dirs(self):
        dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
        self.assertTrue(dirs, "no skills found")
        return dirs

    def test_frontmatter_follows_the_open_standard(self):
        for folder in self.skill_dirs():
            fields, body = frontmatter(folder / "SKILL.md")
            with self.subTest(skill=folder.name):
                self.assertEqual(fields["name"], folder.name)
                self.assertRegex(fields["name"], NAME)
                self.assertLessEqual(len(fields["name"]), 64)
                self.assertTrue(fields["description"])
                self.assertLessEqual(len(fields["description"]), 1024)
                self.assertLess(len(body.splitlines()), 500)
                self.assertLess(len(body.encode()), 24000)

    def test_claude_folder_links_to_the_shared_skills(self):
        claude = ROOT / ".claude" / "skills"
        for folder in self.skill_dirs():
            link = claude / folder.name
            with self.subTest(skill=folder.name):
                self.assertTrue(link.is_symlink(), f"{link} must be a symlink")
                self.assertEqual(link.resolve(), folder.resolve())
        extra = {p.name for p in claude.iterdir()} - {p.name for p in self.skill_dirs()}
        self.assertFalse(extra, f"unexpected entries in .claude/skills: {extra}")

    def test_instruction_files(self):
        self.assertTrue((ROOT / "AGENTS.md").is_file())
        self.assertIn("@AGENTS.md", (ROOT / "CLAUDE.md").read_text(encoding="utf-8").split())

    def test_grok_bot_template_has_no_second_copy_of_the_skills(self):
        self.assertFalse((ROOT / "grok-bot" / "skills").exists())
        self.assertTrue((ROOT / "grok-bot" / "profile.json").is_file())


if __name__ == "__main__":
    unittest.main()
