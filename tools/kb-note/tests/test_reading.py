"""Reading lists, code propagation, rendered labels and duplicate-aware imports."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[2]
KB = TOOLS / "kb-note" / "scripts" / "kb.py"
MERGE = TOOLS / "note-merge.py"
sys.path.insert(0, str(KB.parent))
import kb
import reading


class ReadingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "content"
        self.tray = self.root / "tmp"
        self.tray.mkdir(parents=True)
        self.write("index.md", "---\ntitle: Notes\nreading_order: domain-topic-file\n"
                   "cssclasses: [reading-index]\n---\n\nChoose a domain.\n")
        self.topic = "computing/memory"
        self.index = self.topic + "/index.md"
        self.en = self.topic + "/cache_en.md"
        self.zh = self.topic + "/cache_zh.md"
        self.other = "tools/shell/terminal.md"
        self.write("tmp/Cache_EN.md", "# Cache\n\nRead one line from memory.\n\n"
                   "## 1. Access\n\nSee [[#1. Access|this section]] or [[Terminal|the terminal]].\n"
                   "![Miss diagram](Miss.svg)\n")
        self.write("tmp/Cache_ZH.md", "# 缓存\n\n读入一行。\n\n"
                   "## 1. 访问\n\n见 [[#1. 访问|本节]] 或 [[Terminal|终端]]。\n"
                   "![示意图](Miss.svg)\n")
        self.write("tmp/Miss.svg", "<svg><title>Miss</title></svg>")
        self.write("tmp/Timing.md", "# Timing\n\nMeasure memory access time.\n")
        self.write("tmp/Blocks.md", "# Blocks\n\nExplore the block layout.\n")
        self.write("tmp/Shards.md", "# Shards\n\nCompare the partitions.\n")
        self.write("tmp/Terminal.md", "# Terminal\n\nOpen a local terminal.\n\n"
                   "Read [[Cache_EN#1. Access|cache access]], [the timing](Timing.md) or "
                   "[[computing/index|computing]].\n")
        plan = [
            {"topic": self.topic, "sources": ["Cache_EN.md", "Cache_ZH.md", "Miss.svg", "Timing.md"],
             "related": ["storage"]},
            {"topic": "computing/storage", "sources": ["Blocks.md"]},
            {"topic": "computing/arrays", "sources": ["Shards.md"]},
            {"topic": "tools/shell", "sources": ["Terminal.md"]},
        ]
        for job in plan:
            job["sources"] = [str(self.tray / name) for name in job["sources"]]
        self.plan = self.base / "plan.json"
        self.plan.write_text(json.dumps(plan))
        self.command(MERGE, "--plan", self.plan, "--apply")

    def command(self, tool, *args, fails=False):
        result = subprocess.run([sys.executable, "-B", str(tool), "--root", str(self.root),
                                 *map(str, args)], capture_output=True, text=True, timeout=15)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode, int(fails), output)
        return output

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def state(self):
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob("*") if p.is_file()}

    def test_domain_topic_file_and_translation_positions(self):
        v = kb.Vault(self.root)
        codes = reading.codes(v)
        self.assertEqual(set(codes), set(v.files))
        self.assertEqual(codes["index.md"], "")
        self.assertEqual(codes["computing/index.md"], "I")
        self.assertEqual(codes[self.index], "I-A")
        self.assertEqual(codes["computing/arrays/index.md"], "I-C")
        self.assertEqual(codes["tools/shell/index.md"], "II-A")
        self.assertEqual(codes[self.en], "I-A-01")
        self.assertEqual(codes[self.zh], "I-A-01")
        self.assertEqual(codes[self.topic + "/miss.svg"], "I-A-02")
        self.assertEqual(codes[self.topic + "/timing.md"], "I-A-03")
        self.assertEqual(codes["computing/storage/blocks.md"], "I-B-01")
        self.assertEqual(codes[self.other], "II-A-01")
        self.assertEqual(kb.note_title(v.docs[self.en]), "Cache")
        self.assertIn("[[cache_zh|I-A-01 中文版]]", self.read(self.en))
        self.assertIn("[[cache_en|I-A-01 English]]", self.read(self.zh))
        self.assertIn("[[#1. 访问|I-A-01 本节]]", self.read(self.zh))
        self.assertIn("[[cache_en#1. Access|I-A-01 cache access]]", self.read(self.other))
        self.assertIn("[I-A-03 the timing](timing.md)", self.read(self.other))
        self.assertIn("![I-A-02 示意图](miss.svg)", self.read(self.zh))
        self.assertIn("**[I-A-02 miss.svg](miss.svg)**", self.read(self.index))
        self.assertIn("Continue with [[computing/storage/index|I-B Storage]]", self.read(self.index))
        self.assertIn("[[computing/index|I computing]]", self.read(self.other))
        self.assertIn("**[[computing/index|I Computing]]**", self.read("index.md"))
        self.assertIn('title: "I-A-01 Cache"', self.read(self.en))
        for doc in v.docs.values():
            if doc.name == "index":
                self.assertIn("cssclasses: [reading-index]", doc.text)
                self.assertFalse(doc.headings)
        self.assertIn("0 warnings", self.command(KB, "check", "--style", "--all"))
        self.assertIn("I-A-02  miss.svg", self.command(KB, "map"))

    def test_manual_reorder_and_idempotent_preview(self):
        rows = self.read(self.index).splitlines(keepends=True)
        rows[-1], rows[-3] = rows[-3], rows[-1]
        self.write(self.index, "".join(rows))
        before = self.state()
        self.assertIn("reading-code", self.command(KB, "check", fails=True))
        self.assertIn("Preview passed", self.command(KB, "order"))
        self.assertEqual(before, self.state())
        self.command(KB, "order", "--apply")
        self.assertIn("I-A-03 Cache", self.read(self.en))
        self.assertIn("I-A-03 English", self.read(self.zh))
        self.assertIn("I-A-03 cache access", self.read(self.other))
        self.assertIn("I-A-01 the timing", self.read(self.other))
        before = self.state()
        self.assertIn("No changes", self.command(KB, "order", "--apply"))
        self.assertIn("Already merged", self.command(MERGE, "--scan"))
        self.assertIn("Already merged", self.command(MERGE, "--plan", self.plan, "--apply"))
        self.assertEqual(before, self.state())

    def test_insertion_updates_inbound_links_and_keeps_source_order(self):
        new = self.write("tmp/Zoom.md", "# Zoom\n\nInspect the cache entries.\n")
        next_file = self.write("tmp/Access.md", "# Access\n\nApply the observation.\n")
        args = [new, next_file, "--topic", "memory", "--after", "cache_en", "--related", "shell"]
        before = self.state()
        self.assertIn("REFRESH " + self.other, self.command(MERGE, *args))
        self.assertEqual(before, self.state())
        self.command(MERGE, *args, "--apply")
        self.assertIn("I-A-02 Zoom", self.read(self.index))
        self.assertIn("I-A-03 Access", self.read(self.index))
        self.assertIn("I-A-04 Miss diagram", self.read(self.en))
        self.assertIn("I-A-05 the timing", self.read(self.other))
        self.assertIn("II-A Shell", self.read(self.index))
        self.assertIn("Already merged", self.command(MERGE, "--scan"))
        self.assertEqual(new.read_text(), "# Zoom\n\nInspect the cache entries.\n")

    def test_new_topic_and_new_domain_take_the_next_codes(self):
        new = self.write("tmp/Threads.md", "# Threads\n\nRun two tasks together.\n")
        self.command(MERGE, new, "--topic", "computing/processes", "--apply")
        self.assertIn("**[[computing/processes/index|I-D Processes]]**", self.read("computing/index.md"))
        self.assertIn('title: "I-D-01 Threads"', self.read("computing/processes/threads.md"))
        self.assertIn('title: "II-A-01 Terminal"', self.read(self.other))
        art = self.write("tmp/Lines.md", "# Lines\n\nDraw a straight line.\n")
        self.command(MERGE, art, "--topic", "art/drawing", "--apply")
        self.assertIn("**[[art/index|III Art]]**", self.read("index.md"))
        self.assertIn("**[[art/drawing/index|III-A Drawing]]**", self.read("art/index.md"))
        self.assertIn('title: "III-A-01 Lines"', self.read("art/drawing/lines.md"))
        self.assertIn("No changes", self.command(KB, "order"))

    def test_directory_puts_attachments_beside_first_use_and_rescans_cleanly(self):
        image = self.write("tmp/lab/Diagram.svg", "<svg><title>Nonempty</title></svg>")
        self.write("tmp/lab/Start.md", '# Getting started\n\nRead [the diagram][art].\n\n'
                   '<img src="Diagram.svg">\n\n[art]: Diagram.svg\n')
        self.write("tmp/lab/Verify.md", "# Verification\n\nCheck [art].\n\n[art]: Diagram.svg\n")
        self.command(MERGE, image.parent, "--topic", "memory", "--apply")
        self.assertIn("I-A-04 Getting started", self.read(self.index))
        self.assertIn("I-A-05 diagram.svg", self.read(self.index))
        self.assertIn("I-A-06 Verification", self.read(self.index))
        self.assertIn('alt="I-A-05 diagram.svg"', self.read(self.topic + "/start.md"))
        self.assertIn("[I-A-05 art][art]", self.read(self.topic + "/verify.md"))
        self.assertIn("Already merged", self.command(MERGE, "--scan"))
        before = self.state()
        self.assertIn("Already merged", self.command(MERGE, "--apply"))
        self.assertEqual(before, self.state())

    def test_attachment_only_topic_has_a_numbered_entry(self):
        diagram = self.write("tmp/Drawing.svg", "<svg><title>Layout</title></svg>")
        self.command(MERGE, diagram, "--topic", "computing/diagrams", "--apply")
        self.assertIn("**[I-D-01 drawing.svg](drawing.svg)**", self.read("computing/diagrams/index.md"))
        self.assertIn("Already merged", self.command(MERGE, "--scan"))

    def test_ambiguous_malformed_or_broken_lists_never_write(self):
        original = self.read(self.index)
        last = original.strip().splitlines()[-1]
        for edit in (original + "\n## Related\n", original + last + "\n",
                     original.replace(last, ""), original.replace(last, "Read this next."),
                     original.replace("** — ", "** ", 1)):
            with self.subTest(edit=edit):
                self.write(self.index, edit)
                before = self.state()
                self.assertIn("reading-order", self.command(KB, "check", fails=True))
                self.command(KB, "order", "--apply", fails=True)
                self.assertEqual(before, self.state())
        self.write(self.index, original)
        src = self.write("tmp/Other.md", "Read this observation.\n")
        before = self.state()
        for option in (["--after", "unknown"], ["--section", "Related"]):
            self.command(MERGE, src, "--topic", "memory", *option, "--apply", fails=True)
        self.assertEqual(before, self.state())


    def test_tables_embeds_references_html_and_protected_text(self):
        original = self.read(self.other)
        code = ("`[[timing|example]]`\n\n```markdown\n[[timing|example]]\n```\n\n"
                "$$\n[[timing|not a link]]\n$$\n\n<!-- [[timing|ignored]] -->\n"
                "[outside](https://example.test/timing) [email](mailto:hello@example.test)\n")
        raw = (r"| [[cache_en#1. Access\|test]] | [[timing]] |" + "\n"
               "[an `inline` label](<timing.md> \"keep this\") and [[#1. Section|section]].\n"
               "See [full][t], [t][] and [t].\n\n[t]: timing.md\n\n"
               '<a href="timing.md" title="keep">test</a>\n'
               '<img src="miss.svg" alt="Miss">\n'
               "![[miss.svg|400x300]]\n\n[home](/)\n\n")
        self.write(self.other, original + "\n## 1. Section\n\n" + raw + code)
        self.command(KB, "order", "--apply")
        result = self.read(self.other)
        for expected in [r"[[cache_en#1. Access\|I-A-01 test]]", r"[[timing\|I-A-03 timing]]",
                         '[I-A-03 an `inline` label](<timing.md> "keep this")',
                         "[[#1. Section|II-A-01 section]]",
                         "[I-A-03 full][t], [I-A-03 t][t] and [I-A-03 t][t].",
                         "[t]: timing.md", '<a href="timing.md" title="keep">I-A-03 test</a>',
                         '<img src="miss.svg" alt="I-A-02 Miss">', "![[miss.svg|I-A-02 miss.svg|400x300]]",
                         "[home](/)", code]:
            self.assertIn(expected, result)
        self.assertIn("No changes", self.command(KB, "order", "--apply"))

    def test_external_repeat_and_editorial_review_survive_number_changes(self):
        original = self.base / "desk.md"
        original.write_text("# Desk\n\nCheck [[timing]] on this machine.\n")
        args = [original, "--topic", "memory", "--apply"]
        self.command(MERGE, *args)
        self.assertIn("No changes", self.command(MERGE, *args))
        self.write("tmp/Review.md", "An editorial summary of the cache note.")
        self.command(MERGE, "--record", "Review.md", self.en, "--apply")
        src = self.write("tmp/Overview.md", "# Overview\n\nStart with the three cases.\n")
        self.command(MERGE, src, "--topic", "memory", "--after", "@start", "--apply")
        self.assertIn("I-A-01 Overview", self.read(self.index))
        self.assertIn("MERGED Review.md", self.command(MERGE, "--scan"))
        self.assertIn("No changes", self.command(MERGE, *args))
        self.write(self.en, self.read(self.en).replace("one line", "two lines"))
        self.assertIn("REVIEW Review.md", self.command(MERGE, "--scan"))
        original.write_text("# Desk\n\nCheck [[blocks]] on this machine.\n")
        self.assertIn("Different content", self.command(MERGE, *args, fails=True))

    def test_label_check_on_rendered_pages(self):
        v = kb.Vault(self.root)
        out = self.base / "site"
        for rel in v.files:
            target = out / (kb.path_slug(rel) + (".html" if rel in v.docs else ""))
            target.parent.mkdir(parents=True, exist_ok=True)
            if rel not in v.docs:
                target.write_bytes((v.root / rel).read_bytes())
                continue
            doc = v.docs[rel]
            html = ["<article>"]
            for link in doc.links:
                dest = reading.destination(v, doc, link)
                href = "/" + kb.path_slug(dest)
                if link.embed:
                    html.append(f'<img src="{href}">')
                else:
                    html.append(f'<a href="{href}">{reading.codes(v)[dest]} <em>Title</em></a>')
            target.write_text("".join(html) + "</article>")
        self.assertIn("RESULT: PASS", self.command(KB, "check", "--site", out))
        page = out / (self.other[:-3] + ".html")
        page.write_text(page.read_text().replace("I-A-01 ", "I-A-99 "))
        self.assertIn("site-label", self.command(KB, "check", "--site", out, fails=True))
        page.write_text("<article></article>")
        self.assertIn("site-missing-label", self.command(KB, "check", "--site", out, fails=True))

    def test_roman_and_letter_boundaries(self):
        self.assertEqual([reading.roman(i) for i in (4, 9, 14, 40)], ["IV", "IX", "XIV", "XL"])
        self.assertEqual([reading.letter(i) for i in (26, 27, 52, 53, 703)], ["Z", "AA", "AZ", "BA", "AAA"])
        self.assertEqual(reading.bare("IV.AA.100 Lab"), "IV.AA.100 Lab")
        self.assertEqual(reading.bare("XIV-AA-100 IV-B Lab"), "Lab")
        self.assertEqual(reading.bare("VII Operating systems", domain=True), "Operating systems")
        self.assertEqual(reading.bare("VII Operating systems"), "VII Operating systems")
        for text in ("CI-CD pipeline", "MD-5 hash", "Infrastructure"):
            self.assertEqual(reading.bare(text, domain=True), text)
        self.assertEqual(reading.bare("C Language", domain=True), "C Language")
        self.assertEqual(reading.prefix_of(""), "")


if __name__ == "__main__":
    unittest.main()

