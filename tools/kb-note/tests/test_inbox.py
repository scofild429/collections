"""Exercise the same read-only comparison and import commands used by note-merge."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[2]
MERGE = TOOLS / "note-merge.py"
KB = TOOLS / "kb-note" / "scripts" / "kb.py"
TOPIC = "programming/rust"


def inventory(root):
    # The timestamp also catches writes of identical content.
    return {f.relative_to(root): (f.read_bytes(), f.stat().st_mtime_ns)
            for f in root.rglob("*") if f.is_file()}


class InboxTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "content"
        self.tray = self.root / "tmp"
        self.tray.mkdir(parents=True)
        self.topic = self.root / TOPIC

    def write(self, name, text):
        path = self.tray / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def command(self, *args, tool=MERGE, fails=False):
        result = subprocess.run([sys.executable, "-B", str(tool), "--root", str(self.root),
                                 *map(str, args)], capture_output=True, text=True, timeout=15, cwd=self.base)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode, 1 if fails else 0, output)
        return output

    def test_missing_and_empty_inbox_are_no_ops(self):
        for args in ([], ["--scan"], ["--apply"], ["--topic", TOPIC, "--apply"]):
            self.assertIn("empty", self.command(*args))
        self.tray.rmdir()
        self.assertIn("empty", self.command("--apply"))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_inbox_is_excluded_from_all_published_note_checks(self):
        self.write("Source.md", "Actual published note.")
        self.command("--topic", TOPIC, "--apply")
        self.write("Odd/DEPTH/Even/More/Data_ZH.md", "[[Broken link]]")
        self.write("Odd/RAW.PDF", "never published")
        result = self.command("check", "--all", tool=KB)
        self.assertIn("4 notes, 4 files", result)
        self.assertNotIn("Broken link", result)
        self.assertNotIn("Data_ZH", self.command("map", tool=KB))
        self.assertNotIn("Odd", self.command("find", "Broken link", "--zh", tool=KB))
        snap = self.base / "snapshot.json"
        self.command("snapshot", "--out", snap, tool=KB)
        self.assertFalse(any(f.startswith("tmp/") for f in json.loads(snap.read_text())["files"]))

    def test_renamed_duplicates_do_not_modify_the_collection_or_inputs(self):
        self.write("First.md", "# Rust ownership\n\nA worked example of borrowing.\n")
        self.write("Figure.PNG", "graph bytes")
        original = inventory(self.tray)
        self.command("--topic", TOPIC, "--apply")
        self.assertEqual(inventory(self.tray), original)
        self.write("Another title.md", "# Rust ownership\n\nA worked example of borrowing.\n")
        self.write("new/Plot.png", "graph bytes")
        self.write("Published.md", (self.topic / "first.md").read_text())
        before = inventory(self.root)
        for args in (["--scan"], ["--apply"], ["--topic", "other/new-topic", "--apply"]):
            result = self.command(*args)
            self.assertIn("Already merged", result)
            self.assertIn("MERGED Another title.md -> " + TOPIC + "/first.md", result)
            self.assertIn("MERGED new/Plot.png -> " + TOPIC + "/figure.png", result)
            self.assertEqual(inventory(self.root), before)
        self.assertFalse((self.root / "other").exists())

    def test_mixed_inbox_uses_existing_files_and_rewrites_links(self):
        self.write("Original.md", "# Reference\n\nUseful material here.")
        self.write("Assets/Graph.PNG", "graph bytes")
        self.command("--topic", TOPIC, "--apply")
        self.write("rust/Photo.PNG", "graph bytes")
        self.write("rust/Next.md", "See [[../Original|the original]] and ![[Photo.PNG]].")
        original = inventory(self.tray)
        before = inventory(self.root)
        self.assertIn("Preview passed", self.command())
        self.assertEqual(inventory(self.root), before)
        self.assertIn("Applied 2 file changes", self.command("--apply"))
        self.assertEqual(inventory(self.tray), original)
        self.assertIn("[[original|the original]] and ![[graph.png]]", (self.topic / "next.md").read_text())
        self.assertFalse((self.topic / "photo.png").exists())
        self.assertEqual((self.topic / "index.md").read_text().count("[[next|"), 1)
        self.assertIn("Already merged", self.command("--apply"))

    def test_duplicate_files_in_one_batch_keep_one_target(self):
        self.write("A.md", "# First\n\nA useful introduction.")
        self.write("B.md", "# First\n\nA useful introduction.")
        self.write("Example.md", "See [[B|example]].")
        self.write("Pic.png", "bytes")
        self.write("Copy.png", "bytes")
        self.assertIn("COPY B.md", self.command("--topic", TOPIC, "--apply"))
        self.assertEqual(sorted(p.name for p in self.topic.iterdir()),
                         ["a.md", "copy.png", "example.md", "index.md"])
        self.assertIn("[[a|example]]", (self.topic / "example.md").read_text())
        self.assertIn("Already merged", self.command("--scan"))

    def test_existing_language_switches_and_renamed_attachments(self):
        self.write("Trait_EN.md", '---\ntitle: "Traits"\ncustom: 123\n---\n# Traits\n\n'
                   '[[Trait_ZH|中文版]]\n\n## 1. Test\n\n![[Diagram A.png]]\n')
        self.write("Trait_ZH.md", "# 特征\n\n[[Trait_EN|English]]\n\n## 1. 测试\n\n![[Diagram A.png]]\n")
        self.write("Diagram A.png", "image bytes")
        self.command("--topic", TOPIC, "--prefix", "book", "--apply")
        before = inventory(self.root)
        self.assertIn("Already merged", self.command("--apply"))
        self.assertEqual(inventory(self.root), before)
        self.assertIn("[[book-trait_zh|中文版]]", (self.topic / "book-trait_en.md").read_text())

    def test_partial_overlap_can_be_consolidated_and_referenced(self):
        passage = "A long shared passage that already belongs to one complete article about memory."
        self.write("Full.md", "# Full article\n\n" + passage + "\n\nA second example.")
        self.command("--topic", TOPIC, "--apply")
        self.write("Extract.md", passage)
        self.write("New.md", "See [[Extract|this example]].")
        self.assertIn("REVIEW Extract.md", self.command("--scan"))
        before = inventory(self.root)
        self.assertIn("No changes", self.command("--apply", fails=True))
        self.assertEqual(inventory(self.root), before)
        self.command("--topic", "rust", "--reuse", "Extract.md", TOPIC + "/full.md", "--apply")
        self.assertFalse((self.topic / "extract.md").exists())
        self.assertIn("[[full|this example]]", (self.topic / "new.md").read_text())
        self.assertIn("Already merged", self.command("--reuse", "Extract.md", TOPIC + "/full.md", "--apply"))

    def test_same_name_or_title_does_not_hide_new_information(self):
        text = "---\ntitle: Case\ntags: [rust]\n---\n\nUse `-a`.\n\n```sh\nread -r name\n```"
        self.write("Example.md", text)
        self.command("--topic", TOPIC, "--apply")
        for changed in (text.replace("rust", "system"), text.replace("-r", "-R"),
                        text.replace("-a", "-A"), text + "\n\nOne more example."):
            with self.subTest(changed=changed):
                self.write("Example.md", changed)
                self.assertIn("REVIEW Example.md", self.command("--scan"))
                before = inventory(self.root)
                self.assertIn("Different content", self.command("--topic", "rust", "--apply", fails=True))
                self.assertEqual(inventory(self.root), before)

    def test_plan_for_multiple_topics_with_nested_sources_and_links(self):
        self.write("one/Sample.md", "# Sample\n\nSee [[../two/Next|next]].")
        self.write("two/Next.md", "# Next\n\nSee [first](../one/Sample.md).")
        plan = self.base / "batches.json"
        plan.write_text(json.dumps([
            {"topic": TOPIC, "sources": ["content/tmp/one"], "related": ["python"]},
            {"topic": "programming/python", "sources": ["content/tmp/two"]},
        ]))
        self.command("--plan", plan, "--apply")
        before = inventory(self.root)
        self.assertIn("Already merged", self.command("--plan", plan, "--apply"))
        self.assertEqual(inventory(self.root), before)
        self.write("two/Loops.md", "A new page referencing [[../one/Sample]].")
        self.command("--plan", plan, "--apply")
        self.assertIn("[[sample]]", (self.topic.parent / "python/loops.md").read_text())
        self.assertIn("Already merged", self.command("--scan"))

    def test_hidden_unpublished_and_published_sources_are_never_copied(self):
        hidden = self.write("private/Secret.md", "Do not import.")
        self.write(".settings/hidden.md", "Do not import.")
        self.write("Allowed.md", "Ordinary note.")
        result = self.command("--topic", TOPIC, "--apply")
        self.assertIn("SKIP", result)
        self.assertFalse((self.topic / "secret.md").exists())
        self.write("Draft.md", "---\ndraft: true\n---\nDraft.")
        before = inventory(self.root)
        for path in (hidden, self.root, self.topic, self.topic / "allowed.md",
                     self.tray / "Draft.md", self.tray):
            self.command(path, "--topic", TOPIC, "--apply", fails=True)
        self.assertEqual(inventory(self.root), before)

    def test_inbox_and_parent_symlinks_are_not_followed(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "note.md").write_text("Outside file.")
        self.tray.rmdir()
        self.tray.symlink_to(outside, target_is_directory=True)
        self.command("--apply", fails=True)
        self.command(self.tray / "note.md", "--topic", TOPIC, "--apply", fails=True)
        self.assertFalse(self.topic.exists())

    def test_scan_reports_unreadable_inputs_and_includes_nested_tmp_directories(self):
        eligible = self.write("tmp/Examples/Useful.md", "Useful example.")
        self.write("Draft.md", "---\npublish: false\n---\nDraft.")
        (self.tray / "Corrupt.md").write_bytes(b"\xff\x80")
        before = inventory(self.root)
        report = self.command("--scan")
        self.assertIn("NEW tmp/Examples/Useful.md", report)
        self.assertIn("HOLD Draft.md", report)
        self.assertIn("HOLD Corrupt.md", report)
        self.command("--topic", TOPIC, "--apply", fails=True)
        self.assertEqual(inventory(self.root), before)
        self.command(eligible, "--topic", TOPIC, "--apply")
        self.assertTrue((self.topic / "useful.md").exists())
        report = self.command("--scan")
        self.assertIn("MERGED tmp/Examples/Useful.md", report)
        self.assertNotIn("Already merged", report)

    def test_verified_editorial_merges_are_remembered_until_either_side_changes(self):
        self.write("Part_EN.md", "# Testing\n\nA worked example of borrowing a value.")
        self.write("Part_ZH.md", "# 测试\n\n借用变量的例子。")
        self.command("--topic", TOPIC, "--apply")
        source = self.write("Lab.md", "An example: borrowing a variable.")
        en, zh = TOPIC + "/part_en.md", TOPIC + "/part_zh.md"
        flags = ["--record", "Lab.md", en, "--record", "Lab.md", zh]
        before = inventory(self.base)
        self.assertIn("Preview only", self.command(*flags))
        self.assertEqual(inventory(self.base), before)
        self.command(*flags, "--apply")
        self.assertEqual(inventory(self.root), {p.relative_to("content"): item for p, item in before.items()})
        record = next((self.base / ".quartz-cache").glob("note-merge-*.json"))
        self.assertNotIn("borrowing a variable", record.read_text())
        before = inventory(self.base)
        self.assertIn(f"MERGED Lab.md -> {en}, {zh}", self.command("--scan"))
        self.assertIn("Already merged", self.command("--apply"))
        self.assertIn("No changes", self.command(*flags, "--apply"))
        self.assertEqual(inventory(self.base), before)
        self.write("Lab.md", "New evidence from a second run.")
        self.assertIn("REVIEW Lab.md", self.command("--scan"))
        source.write_text("An example: borrowing a variable.")
        self.assertIn("Already merged", self.command("--scan"))
        target = self.root / zh
        target.write_text(target.read_text().replace("借用变量的例子。", "只保留标题。"))
        self.assertIn("REVIEW Lab.md", self.command("--scan"))
        self.assertNotIn("Already merged", self.command("--scan"))

    def test_rewritten_org_note_can_be_recorded(self):
        self.write("Article.md", "# Bellman\n\nThe value of a state, derived step by step.")
        self.command("--topic", TOPIC, "--apply")
        self.write("RL.org", "* Bellman\nv(s) = r + gamma v(s')\n")
        self.write("Plot.bin", "not a note")
        page = TOPIC + "/article.md"
        self.assertIn("NEW RL.org", self.command("--scan"))
        self.command("--record", "Plot.bin", page, "--apply", fails=True)
        self.command("--record", "RL.org", page, "--apply")
        self.assertIn(f"MERGED RL.org -> {page}", self.command("--scan"))

    def test_review_mapping_rejects_missing_or_unpublished_files(self):
        self.write("Article.md", "Reference note.")
        self.command("--topic", TOPIC, "--apply")
        self.write("Lab.md", "Editorially merged.")
        self.write("private/Secret.md", "Private.")
        before = inventory(self.base)
        page = TOPIC + "/article.md"
        for source, target in [("Lab.md", "tmp/Article.md"), ("../index.md", page),
                               ("private/Secret.md", page), ("Lab.md", "missing.md")]:
            self.command("--record", source, target, "--apply", fails=True)
        self.command("--record", "Lab.md", page, "--scan", fails=True)
        self.assertEqual(inventory(self.base), before)

    def test_review_cache_is_optional_and_never_uses_symlinks(self):
        self.write("Article.md", "Existing prose.")
        self.command("--topic", TOPIC, "--apply")
        self.write("Different.md", "Editorial summary.")
        cache = self.base / ".quartz-cache"
        outside = self.base / "other"
        outside.mkdir()
        cache.symlink_to(outside, target_is_directory=True)
        self.command("--record", "Different.md", TOPIC + "/article.md", "--apply", fails=True)
        self.assertFalse(inventory(outside))
        cache.unlink()
        self.assertIn("NEW Different.md", self.command("--scan"))


if __name__ == "__main__":
    unittest.main()
