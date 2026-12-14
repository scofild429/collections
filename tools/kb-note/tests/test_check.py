"""Checks for local navigation, before/after inventories and Quartz output."""

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import kb


class CheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "content"
        self.site = Path(tmp.name) / "public"
        self.topic = "computing/memory"
        self.note = self.topic + "/cache.md"
        self.asset = self.topic + "/latency.png"
        self.index = self.topic + "/index.md"
        for parent, child in (("", "computing"), ("computing", self.topic)):
            self.write((parent + "/" if parent else "") + "index.md",
                       f"---\ntitle: Index\n---\n\nChoose a topic.\n\n- [[{child}/index|Next]]\n")
        self.write(self.index, "---\ntitle: Memory\n---\n\nRead about caches.\n\n- [[cache|Cache]]\n")
        self.write(self.note, "---\ntitle: Cache\npermalink: old/former-cache\n---\n\n"
                   f"[[{self.topic}/index|Memory]]\n\n## Latency\n\n![Plot](latency.png)\n")
        self.write(self.asset, "original graph")
        self.vault = kb.Vault(self.root)

    def write(self, name, text, site=False):
        path = (self.site if site else self.root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def codes(self):
        return {issue.code for issue in kb.run_checks(kb.Vault(self.root))}

    def test_structure_and_navigation(self):
        self.assertEqual(self.codes(), set())
        self.write(self.index, "---\ntitle: Memory\n---\n\n- [[cache|Cache]]\n")
        self.assertEqual(self.codes(), {"no-intro"})
        self.write(self.index, "---\ntitle: Memory\n---\n\nRead about caches.\n")
        self.write(self.note, "---\ntitle: Cache\n---\n\n![Plot](latency.png)\n")
        self.assertEqual(self.codes(), {"not-in-index", "no-topic-link"})
        self.write("computing/UPPER.md", "Too high.")
        self.write(self.topic + "/extra/unnecessary.md", "Too deep.")
        self.assertTrue({"uppercase-path", "wrong-depth", "too-deep", "no-index"} <= self.codes())

    def test_check_does_not_confuse_examples_with_actual_links(self):
        note = self.root / self.note
        text = note.read_text() + "\n`[[unknown]]`\n\n```md\n[[unknown]]\n```\n"
        self.write(self.note, text + "See [[#Latency]].\n")
        self.assertEqual(self.codes(), set())
        self.write(self.note, text + "See [[#Gone]] and [[unknown]].\n")
        self.assertEqual(self.codes(), {"broken-anchor", "broken-link"})

    def test_style_review_is_optional_and_does_not_rewrite_headings(self):
        body = (f"---\ntitle: Cache\n---\n\n# Cache\n\n[[{self.topic}/index|Memory]]\n\n"
                "## Latency\n\n### 1.3 Examples\n\n![Plot](latency.png)\n")
        self.write(self.note, body)
        self.assertEqual(self.codes(), set())
        suggestions = list(kb.style_checks(kb.Vault(self.root)))
        self.assertEqual({i.code for i in suggestions},
                         {"style-title", "style-intro", "style-section", "style-subsection"})
        self.assertTrue(all(i.level == "WARN" for i in suggestions))
        self.assertEqual((self.root / self.note).read_text(), body)
        self.write(self.note, body.replace("# Cache\n\n", "")
                   .replace("## Latency", "Measure the cost of a read.\n\n## 1. Latency")
                   .replace("1.3", "1.1"))
        self.assertFalse(list(kb.style_checks(kb.Vault(self.root))))

    def test_style_review_keeps_explorer_titles_on_one_line(self):
        body = (f"---\ntitle: \"{{}}\"\n---\n\n[[{self.topic}/index|Memory]]\n\n"
                "Measure the cost of a read.\n\n## 1. Latency\n\n![Plot](latency.png)\n")
        explorer = lambda: [i for i in kb.style_checks(kb.Vault(self.root)) if i.code == "style-explorer"]
        self.write(self.note, body.format("I-A-01 Cache Lines and Latency"))
        self.assertEqual([i.file for i in explorer()], [self.note])
        self.write(self.note, body.format("I-A-01 Cache Lines"))
        self.assertFalse(explorer())
        self.write(self.index, "---\ntitle: I-A Memory Hierarchy and Caches\n---\n\nRead about caches.\n\n"
                   "- [[cache|Cache]]\n")
        self.assertEqual([i.file for i in explorer()], [self.index])

    def test_style_review_checks_the_order_of_language_and_topic_links(self):
        rel = self.topic + "/memory_notes_en.md"
        self.write(rel, f"---\ntitle: Memory\n---\n\n[[{self.topic}/index|Memory]] · "
                   "[[memory_notes_zh|中文版]]\n\nAn introduction.\n")
        codes = {i.code for i in kb.style_checks(kb.Vault(self.root)) if i.file == rel}
        self.assertEqual(codes, {"style-switch", "style-name"})
        self.write(rel, "---\ntitle: Memory\n---\n\n[[memory_notes_zh|中文版]]\n\nAn introduction.\n")
        codes = {i.code for i in kb.style_checks(kb.Vault(self.root)) if i.file == rel}
        self.assertEqual(codes, {"style-nav", "style-name"})

    def test_snapshot_matches_each_asset_once_and_reports_replacements(self):
        snap = kb.make_snapshot(self.vault)
        moved = self.topic + "/different.png"
        (self.root / self.asset).rename(self.root / moved)
        report = kb.loss_report(kb.Vault(self.root), snap)
        self.assertEqual(report["renamed_assets"], {self.asset: moved})
        self.assertFalse(report["removed_assets"])
        self.write(self.asset, "original graph")
        duplicate = kb.make_snapshot(kb.Vault(self.root))
        (self.root / moved).unlink()
        report = kb.loss_report(kb.Vault(self.root), duplicate)
        self.assertEqual(report["removed_assets"], [moved])
        self.write(self.asset, "changed bytes")
        report = kb.loss_report(kb.Vault(self.root), snap)
        self.assertEqual(report["changed_assets"], [self.asset])

    def site_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return {issue.code for issue in kb.check_site(self.vault, self.site)}

    def test_real_html_targets_ids_redirects_and_copied_assets(self):
        for rel in self.vault.docs:
            path = rel.removesuffix(".md") + ".html"
            if rel == self.index:
                body = '<a href="cache#latency">Cache</a>'
            elif rel == self.note:
                body = '<a href="./">Memory</a><h2 id="latency">Latency</h2><img src="latency.png">'
            else:
                child = self.vault.docs[rel].links[0].target.removesuffix("index")
                body = f'<a href="/{child}">Next</a>'
            self.write(path, f"<article>{body}</article>", site=True)
        self.write(self.asset, "original graph", site=True)
        url = "../" + self.note.removesuffix(".md")
        self.write("old/former-cache.html", f'<link rel="canonical" href="{url}">'
                   f'<meta http-equiv="refresh" content="0;url={url}">', site=True)
        self.assertEqual(self.site_codes(), set())
        self.write(self.topic + "/index.html", '<article><a href="cache#gone">Cache</a></article>', site=True)
        self.assertEqual(self.site_codes(), {"site-anchor"})
        self.write("old/former-cache.html", "<p>Not a redirect</p>", site=True)
        self.write(self.asset, "changed", site=True)
        self.write("index.html", '<nav><a href="/computing/">Sidebar</a></nav>'
                   '<article><a href="/absent">Missing</a></article>', site=True)
        self.assertEqual(self.site_codes(), {"site-anchor", "bad-redirect", "asset-changed",
                                             "site-link", "not-rendered", "site-unreachable"})


if __name__ == "__main__":
    unittest.main()
