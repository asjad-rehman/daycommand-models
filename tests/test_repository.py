import hashlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LICENSE_COPY = ROOT / "licenses" / "Qwen2.5-1.5B-Instruct-LICENSE.txt"


class RepositoryTests(unittest.TestCase):
    def test_checksums_are_published_in_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        lines = (ROOT / "SHA256SUMS").read_bytes().decode("ascii").split("\n")
        self.assertEqual(lines[-1], "", "SHA256SUMS must end with a newline")
        names = []
        for line in lines[:-1]:
            match = re.fullmatch(r"([0-9a-f]{64})  (\S+\.gguf)", line)
            self.assertIsNotNone(match, f"bad SHA256SUMS line: {line!r}")
            digest, name = match.groups()
            self.assertIn(digest, readme)
            self.assertIn(name, readme)
            names.append(name)
        self.assertTrue(names)
        self.assertEqual(len(names), len(set(names)))

    def test_license_copy_is_verbatim(self):
        digest = hashlib.sha256(LICENSE_COPY.read_bytes()).hexdigest()
        self.assertIn(digest, (ROOT / "NOTICE").read_text(encoding="utf-8"))

    def test_relative_links_resolve(self):
        for page in sorted(ROOT.glob("*.md")):
            text = page.read_text(encoding="utf-8")
            for target in re.findall(r"\]\(([^)\s]+)\)", text):
                if re.match(r"[a-z]+:", target) or target.startswith("#"):
                    continue
                path = target.split("#", 1)[0]
                with self.subTest(page=page.name, link=target):
                    self.assertTrue((page.parent / path).exists())


if __name__ == "__main__":
    unittest.main()
