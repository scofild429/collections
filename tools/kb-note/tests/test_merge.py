"""End-to-end import checks on disposable vaults. No real notes or network required."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[2]
MERGE = TOOLS / "note-merge.py"
FORMER = TOOLS / "kb-merge.py"
KB = TOOLS / "kb-note" / "scripts" / "kb.py"
TOPIC = "programming/rust"


def inventory(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class MergeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src = self.base / "input"
        self.root = self.base / "content"
        self.src.mkdir()
        self.root.mkdir()
        self.folder = self.root / TOPIC

    def write(self, name, content):
        path = self.src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def command(self, *args, tool=MERGE, fails=False):
        result = subprocess.run(
            [sys.executable, "-B", str(tool), "--root", str(self.root), *map(str, args)],
            capture_output=True, text=True, cwd=self.base, timeout=15,
        )
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode, 1 if fails else 0, output)
        return output

    def apply(self, *args, topic=TOPIC, fails=False):
        return self.command(*args, "--topic", topic, "--apply", fails=fails)

    def test_preview_then_idempotent_import(self):
        self.write("Ownership.md", "# Rust ownership\n\nA worked example of borrowing.\n")
        original = inventory(self.src)
        args = [self.src, "--topic", TOPIC, "--title", "Rust", "--intro", "Learn by example."]
        self.assertIn("Preview passed", self.command(*args))
        self.assertEqual(list(self.root.iterdir()), [])
        self.command(*args, "--apply")
        self.assertEqual((self.folder / "ownership.md").read_text().count("Rust ownership"), 1)
        self.assertIn("[[programming/rust/index|Rust]]", (self.folder / "ownership.md").read_text())
        self.assertIn("A worked example", (self.folder / "index.md").read_text())
        self.assertEqual(len(inventory(self.root)), 4)
        before = inventory(self.root)
        self.assertIn("No changes", self.command(*args, "--apply"))
        self.assertEqual(before, inventory(self.root))
        self.assertEqual(inventory(self.src), original)
        self.assertIn("0 warnings", self.command("check", "--all", tool=KB))

    def test_wiki_markdown_html_and_reference_links(self):
        code = '```text\n![[Ignore.PNG]]\n[F](Missing.md)\n```\n\n`[[Also Missing]]`'
        self.write("Read Me.md", """# Read me

[[My Note]] · [[My Note#A heading|one]] · [My Note.md](My%20Note.md)
[ref]: <My Note.md#A-heading> "custom"
![test](<Media/My Image.PNG> "label")
<img src="Media/My%20Image.PNG">
![[Media/My Image.PNG|400]]
[External](https://example.net/Doc.md#x)

""" + code)
        self.write("My Note.md", "# Body\n\n## A heading\n\nText.\n")
        self.write("Media/My Image.PNG", "attachment bytes")
        self.apply(self.src, "--prefix", "book")
        text = (self.folder / "book-read-me.md").read_text()
        self.assertIn("[[book-my-note|My Note]]", text)
        self.assertIn("[[book-my-note#A heading|one]]", text)
        self.assertIn("[My Note.md](book-my-note.md)", text)
        self.assertIn('[ref]: <book-my-note.md#A-heading> "custom"', text)
        self.assertIn('![test](<book-my-image.png> "label")', text)
        self.assertIn('<img src="book-my-image.png">', text)
        self.assertIn('![[book-my-image.png|400]]', text)
        self.assertIn("https://example.net/Doc.md#x", text)
        self.assertIn(code, text)
        self.assertEqual((self.folder / "book-my-image.png").read_bytes(), b"attachment bytes")

    def test_pairs_with_metadata_and_existing_language_lines(self):
        self.write("Trait_EN.md", '---\ntitle: "Traits"\ncustom: 123\n---\n# Traits\n\n'
                   '[[Trait_ZH|中文版]]\n\n## 1. Test\n\nExample.\n')
        self.write("Trait_ZH.md", "# 特征\n\n## 1. 测试\n\n示例。\n")
        self.apply(self.src)
        en = (self.folder / "trait_en.md").read_text()
        zh = (self.folder / "trait_zh.md").read_text()
        self.assertEqual(en.count("[[trait_zh"), 1)
        self.assertIn("custom: 123", en)
        self.assertIn("unlisted: true", zh)
        self.assertIn("[[trait_en|English]]", zh)
        index = (self.folder / "index.md").read_text()
        self.assertIn("[[trait_en|Traits]]", index)
        self.assertNotIn("trait_zh", index)
        self.assertIn("0 warnings", self.command("check", "--all", tool=KB))

    def test_single_named_translation_must_have_a_partner(self):
        item = self.write("孤立_ZH.md", "示例\n")
        self.assertIn("missing-pair", self.apply(item, fails=True))
        self.assertEqual(inventory(self.root), {})

    def test_incoming_index_and_unicode_names(self):
        self.write("index.md", "# Source guide\n\nSee [[阅读 笔记]].\n")
        self.write("阅读 笔记.md", "# 资料\n\n一段中文。\n")
        self.write("Data Sheet.PDF", "standalone")
        self.apply(self.src)
        self.assertTrue((self.folder / "阅读-笔记.md").exists())
        self.assertIn("[[阅读-笔记|阅读 笔记]]", (self.folder / "rust-source.md").read_text())
        index = (self.folder / "index.md").read_text()
        self.assertIn("[[rust-source|Source guide]]", index)
        self.assertIn("[data-sheet.pdf](data-sheet.pdf)", index)

    def test_existing_topic_handwritten_list_and_legacy_target(self):
        first = self.write("Base.md", "---\ntitle: Basics\npermalink: old/first\n---\nText.\n")
        self.apply(first)
        index = self.folder / "index.md"
        text = index.read_text().replace("- [[base", "1. [[base") + "\n## Related\n\nKeep me.\n"
        index.write_text(text)
        second = self.write("More.md", "See [[Old/First|the original]] and [[Base]].")
        self.apply(second, "--section", "Notes", topic="rust")
        self.assertIn("1. [[base|Basics]]\n2. [[more|More]]\n\n## Related\n\nKeep me.", index.read_text())
        self.assertIn("[[base|the original]]", (self.folder / "more.md").read_text())

    def test_plan_multiple_topics_cross_links_and_related(self):
        self.write("one/Alpha.md", "# Alpha\n\nSee [[../two/Beta#Details|Beta]].")
        self.write("two/Beta.md", "# Beta\n\n## Details\n\nSee [[Alpha]].")
        plan = self.write("plan.json", json.dumps([
            {"topic": TOPIC, "sources": ["one"], "related": ["python"]},
            {"topic": "programming/python", "sources": ["two"]},
        ]))
        self.command("--plan", plan, "--apply")
        self.assertIn("[[beta#Details|Beta]]", (self.folder / "alpha.md").read_text())
        self.assertIn("[[programming/python/index|Python]]", (self.folder / "index.md").read_text())
        self.assertIn("No changes", self.command("--plan", plan, "--apply"))

    def test_collisions_abort_before_any_write(self):
        first = self.write("Base.md", "My version.")
        self.apply(first)
        before = inventory(self.root)
        self.write("Base.md", "A different version.")
        self.write("Read Me.md", "New addition.")
        self.assertIn("Different content", self.apply(self.src, topic="rust", fails=True))
        self.assertEqual(before, inventory(self.root))
        self.assertIn("duplicate-name", self.apply(first, topic="books/reading", fails=True))
        self.assertEqual(before, inventory(self.root))

    def test_normalization_collision(self):
        self.write("New note.md", "Text.")
        self.write("New_Note.md", "Other text.")
        self.assertIn("would use", self.apply(self.src, fails=True))
        self.assertFalse(inventory(self.root))

    def test_missing_file_and_missing_section_abort(self):
        item = self.write("Indexing.md", "See [[Not there]].")
        self.assertIn("missing", self.apply(item, fails=True))
        self.write("Indexing.md", "See [[#Not there]].")
        self.assertIn("broken-anchor", self.apply(item, fails=True))
        self.assertFalse(inventory(self.root))

    def test_explicit_paths_must_match_the_selected_destination(self):
        source = self.write("book/Text.md", "[See](missing/List.md)")
        target = self.write("book/Reference/List.md", "A reading list.")
        self.assertIn("missing", self.apply(source, target, fails=True))
        self.assertFalse(inventory(self.root))
        self.write("book/Text.md", "[See](book/Reference/List.md). See [[programming/rust/]].")
        self.apply(source, target)
        text = (self.folder / "text.md").read_text()
        self.assertIn("[See](list.md)", text)
        self.assertIn("[[programming/rust/index]]", text)
        missing = self.write("Other.md", "See [[wrong/folder/List]].")
        before = inventory(self.root)
        self.assertIn("missing", self.apply(missing, fails=True))
        self.assertEqual(inventory(self.root), before)

    def test_ambiguous_names_across_batches_require_paths(self):
        self.write("one/Same.md", "First.")
        self.write("two/Same.md", "Second.")
        self.write("Intro.md", "See [[Same]].")
        plan = self.write("plan.json", json.dumps([
            {"topic": TOPIC, "sources": ["one", "Intro.md"], "prefix": "one"},
            {"topic": "programming/python", "sources": ["two"], "prefix": "two"},
        ]))
        self.assertIn("ambiguous", self.command("--plan", plan, "--apply", fails=True))
        self.assertFalse(inventory(self.root))
        self.write("Intro.md", "See [[two/Same|second]].")
        self.command("--plan", plan, "--apply")
        self.assertIn("[[two-same|second]]", (self.folder / "one-intro.md").read_text())

    def test_invalid_depth_traversal_and_duplicate_topic(self):
        first = self.write("Base.md", "Hello.")
        for invalid in ("shallow", "path/../../escape", "/a/b", "too/many/levels", "a/private/b"):
            with self.subTest(invalid=invalid):
                self.apply(first, topic=invalid, fails=True)
        self.apply(first)
        other = self.write("Other.md", "Other.")
        self.assertIn("already exists", self.apply(other, topic="books/rust", fails=True))
        self.assertIn("duplicate-title", self.apply(other, "--title", "RUST", topic="books/rs", fails=True))

    def test_hidden_files_links_and_unpublished_notes(self):
        self.write("private/Secret.md", "Private.")
        self.write(".obsidian/config.json", "{}")
        self.write("Public.md", "Ordinary note.")
        (self.src / "linked.md").symlink_to(self.src / "private/Secret.md")
        self.apply(self.src)
        self.assertEqual(len(inventory(self.root)), 4)
        for key in ("draft: true", "password: abc", "unlisted: true", "publish: false",
                    '"draft": true # review', "private: yes", "published: 'false' # on hold"):
            item = self.write("No.md", f"---\n{key}\n---\nNote")
            self.assertIn("unpublished", self.apply(item, fails=True))

    def test_frontmatter_comments_and_aliases_survive(self):
        item = self.write("Allowed.md", "---\ntitle: 'Lesson #2' # comment\n"
                          "draft: false # approved\naliases:\n- old-name # keep\n---\nSee the course.")
        self.apply(item)
        text = (self.folder / "allowed.md").read_text()
        self.assertIn("title: 'Lesson #2' # comment", text)
        self.assertIn("- old-name # keep", text)
        self.assertIn("[Lesson #2](allowed.md)", (self.folder / "index.md").read_text())
        self.apply(self.write("Another.md", "Read [[old-name|the lesson]]."))
        self.assertIn("[[allowed|the lesson]]", (self.folder / "another.md").read_text())

    def test_title_fragment_and_nested_index_section(self):
        self.write("Lesson.md", "# Source title\n\nText.\n")
        self.write("Back.md", "See [top](Lesson.md#source-title).\n")
        self.apply(self.src)
        self.assertIn("# Source title\n", (self.folder / "lesson.md").read_text())
        index = self.folder / "index.md"
        index.write_text(index.read_text() + "\n## Labs\n\n### Setup\n\nInstall first.\n\n### Run\n\nRun it.\n")
        self.apply(self.write("Config.md", "Configuration."), "--section", "Setup", topic="rust")
        text = index.read_text()
        self.assertEqual(text.count("Setup"), 1)
        self.assertIn("Install first.\n\n- [[config|Config]] — Configuration.\n\n### Run", text)

    def test_blocked_symlink_and_rollback_on_concurrent_edit(self):
        # Exercise the actual write phase, including removal of newly created
        # files if an index is edited between preview and apply.
        spec = importlib.util.spec_from_file_location("merge", MERGE)
        merge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(merge)
        self.apply(self.write("First.md", "Content."))
        outside = self.base / "other"
        outside.mkdir()
        (self.root / "escape").symlink_to(outside, target_is_directory=True)
        item = self.write("Second.md", "Other content.")
        self.apply(item, topic="escape/one", fails=True)
        self.assertFalse(inventory(outside))
        (self.root / "escape").unlink()
        vault = merge.kb.Vault(self.root)
        plan = merge.Plan(vault, [merge.Batch("rust", [item])])
        plan.validate()
        index = self.folder / "index.md"
        index.write_text(index.read_text() + "\nEdited concurrently.\n")
        before = inventory(self.root)
        with self.assertRaisesRegex(ValueError, "changed while planning"):
            plan.apply()
        with self.assertRaisesRegex(ValueError, "changed while planning"):
            merge.Plan(vault, [merge.Batch("rust", [item])])
        self.assertEqual(inventory(self.root), before)

    def test_former_name_runs_and_imports_the_same_tool(self):
        result = subprocess.run([sys.executable, "-B", str(FORMER), "--help"],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--topic", result.stdout)
        spec = importlib.util.spec_from_file_location("former", FORMER)
        former = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(former)
        self.assertTrue(callable(former.main) and former.Plan and former.Batch)


if __name__ == "__main__":
    unittest.main()
