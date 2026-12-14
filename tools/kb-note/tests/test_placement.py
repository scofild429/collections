"""Placement suggestions, section numbering and new domains on disposable vaults."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[2]
KB = TOOLS / "kb-note" / "scripts" / "kb.py"
MERGE = TOOLS / "note-merge.py"

NOTES = {
    "cooking/bread": {
        "Sourdough starter": "Feed the sourdough starter with flour, water and a pinch of salt in a warm "
                             "kitchen. The wild yeast and lactic bacteria make the starter rise and smell sour. "
                             "Use the starter in a bread recipe once it doubles.",
        "Kneading dough": "Knead the bread dough with flour, water and salt until the gluten forms a smooth "
                          "sheet. Rest the dough in a warm kitchen, fold it and let it rise. Follow the recipe "
                          "for the resting times.",
        "Baking the loaf": "Heat the oven and bake the loaf in a hot Dutch oven. Steam keeps the crust soft at "
                           "first, then the crust browns. Cool the bread on a rack before slicing, as the recipe "
                           "says.",
    },
    "cooking/soup": {
        "Vegetable stock": "Simmer onions, carrots and celery in water in a large pot for an hour. Strain the "
                           "stock and season the broth with salt. Keep the stock in the kitchen fridge for any "
                           "soup recipe.",
        "Miso soup": "Heat dashi broth in a pot and dissolve miso paste in it. Add tofu and seaweed and do not "
                     "boil the soup after the miso goes in. Season with salt only at the end of the recipe.",
        "Tomato soup": "Roast tomatoes with garlic in a hot oven, then blend them with stock. Simmer the soup in "
                       "a pot with water and salt. Finish the broth with cream and basil, as in the recipe.",
    },
    "computing/git": {
        "Git commits": "A git commit records a snapshot of the files in a repository. Stage changes with git "
                       "add in the terminal and commit them with a message. Inspect the history with git log.",
        "Git branches": "A git branch is a movable pointer to a commit in the repository. Create a branch in "
                        "the terminal, switch to it and commit your files. Merge or rebase the branch onto main "
                        "when the work is done.",
        "Git remotes": "A git remote names another repository on a server host. Fetch and pull commits from the "
                       "remote with a terminal command. Push your branch so that others can review the files "
                       "and history.",
    },
    "computing/docker": {
        "Docker images": "A docker image is built from a Dockerfile with the docker build command in the "
                         "terminal. Tag the image and push it to a registry server. Every host then runs the "
                         "same files in the same container.",
        "Docker containers": "docker run starts a container from an image on the host. Publish ports and mount "
                             "volumes with command options in the terminal. Stop the container with docker stop "
                             "and delete it with docker rm.",
        "Docker volumes": "A docker volume keeps container files on the host. Mount the volume into the "
                          "container with a terminal command. The data outlives the container and the image.",
    },
}


def note(title, text, sections=None):
    """A note with one section per sentence, headed by its first words unless named."""
    sentences = [s.strip().rstrip(".") for s in text.split(". ") if s.strip()]
    body = f"# {title}\n\n{sentences[0]}.\n"
    for i, sentence in enumerate(sentences):
        name = sections[i] if sections else " ".join(sentence.split()[:3]).capitalize()
        body += f"\n## {name}\n\n{sentence}.\n"
    return body


class PlacementTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "content"
        self.src = self.base / "src"
        self.tray = self.root / "tmp"
        self.tray.mkdir(parents=True)
        (self.root / "index.md").write_text("---\ntitle: Notes\nreading_order: domain-topic-file\n"
                                            "cssclasses: [reading-index]\n---\n\nChoose a domain.\n")
        plan = []
        for topic, notes in NOTES.items():
            paths = []
            for title, text in notes.items():
                path = self.src / topic / f"{title}.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                named = ("Setup", "Details", "Pitfalls") if title == "Git commits" else None
                path.write_text(note(title, text, named), encoding="utf-8")
                paths.append(str(path))
            plan.append({"topic": topic, "sources": paths, "title": topic.split("/")[1].capitalize(),
                         "intro": f"Notes about {topic.split('/')[1]}."})
        (self.base / "seed.json").write_text(json.dumps(plan))
        self.run_tool(MERGE, "--plan", self.base / "seed.json", "--apply")

    def run_tool(self, tool, *args, fails=False):
        result = subprocess.run([sys.executable, "-B", str(tool), "--root", str(self.root), *map(str, args)],
                                capture_output=True, text=True, cwd=self.base, timeout=60)
        output = result.stdout + result.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(result.returncode, 1 if fails else 0, output)
        return output

    def inbox(self, name, text):
        path = self.tray / name
        path.write_text(text, encoding="utf-8")
        return path

    def block(self, output, name):
        start = output.index("PLACE " + name)
        end = output.find("\nPLACE ", start + 1)
        return output[start:end if end > 0 else None]

    def test_imports_are_numbered_and_recognized_afterwards(self):
        text = (self.root / "computing/git/git-commits.md").read_text()
        self.assertIn("## 1. Setup", text)
        self.assertIn("## 3. Pitfalls", text)
        self.assertIn("0 warnings", self.run_tool(KB, "check", "--style"))
        self.inbox("Git commits.md", note("Git commits", NOTES["computing/git"]["Git commits"],
                                          ("Setup", "Details", "Pitfalls")))
        self.assertIn("MERGED Git commits.md -> computing/git/git-commits.md", self.run_tool(MERGE, "--scan"))

    def test_suggestions_cover_every_kind_of_placement(self):
        self.inbox("Git stash.md", note("Git stash", "A git stash saves uncommitted changes to the files in a "
                                        "repository. git stash pop restores them onto the branch after a pull or "
                                        "a rebase. The commit history stays clean and the terminal lists the stash."))
        loaf = NOTES["cooking/bread"]["Baking the loaf"]
        self.inbox("Loaf.md", note("Baking the loaf", loaf + " Score the loaf with a sharp blade first."))
        self.inbox("Jam.md", note("Jam making", "Boil fruit with sugar in a wide pot until the jam sets. Test the "
                                  "set on a cold plate in the kitchen. Fill clean jars while the jam is hot and "
                                  "follow the recipe."))
        self.inbox("Roses.md", note("Pruning roses", "Prune rose bushes in late winter with clean shears. Cut each "
                                    "cane above an outward bud and take dead wood from the shrub. Feed the roses "
                                    "with compost in spring."))
        out = self.run_tool(MERGE, "--suggest", "--write-plan", self.base / "plan.json")
        self.assertIn("Tested on this vault", out)
        self.assertIn("-> FILE   in computing/git", self.block(out, "Git stash.md"))
        self.assertIn("-> EXTEND", self.block(out, "Loaf.md"))
        self.assertIn("baking-the-loaf.md", self.block(out, "Loaf.md"))
        self.assertRegex(self.block(out, "Loaf.md"), r"kb\.py .*renumber")
        self.assertIn("--record Loaf.md", self.block(out, "Loaf.md"))
        self.assertIn("-> TOPIC  new topic in cooking", self.block(out, "Jam.md"))
        self.assertIn("-> DOMAIN new domain: NEW-DOMAIN/", self.block(out, "Roses.md"))
        # Suggestions never write to the vault; the plan holds the imports only.
        self.assertFalse(list((self.root / "computing/git").glob("git-stash*")))
        plan = json.loads((self.base / "plan.json").read_text())
        self.assertEqual(sorted(b["topic"].split("/")[0] for b in plan), ["NEW-DOMAIN", "computing", "cooking"])
        # Placeholders must be replaced before anything is imported.
        self.assertIn("Replace the placeholder", self.run_tool(MERGE, "--plan", self.base / "plan.json", fails=True))
        for batch in plan:
            if batch["topic"].startswith("NEW-DOMAIN/"):
                batch.update(topic="garden/roses", title="Roses", intro="Grow and prune roses.",
                             domain_title="Garden", domain_intro="Look after a small garden through the year.")
            elif batch["topic"].startswith("cooking/"):
                batch.update(topic="cooking/preserves", title="Preserves", intro="Keep fruit through the year.")
        (self.base / "plan.json").write_text(json.dumps(plan))
        self.run_tool(MERGE, "--plan", self.base / "plan.json", "--apply")
        self.assertIn("Look after a small garden", (self.root / "garden/index.md").read_text())
        self.assertIn('title: "III Garden"', (self.root / "garden/index.md").read_text())
        self.assertTrue((self.root / "computing/git/git-stash.md").exists())
        self.assertTrue((self.root / "cooking/preserves/jam.md").exists())
        self.assertIn("0 errors", self.run_tool(KB, "check", "--style"))
        # The vault has grown: a second rose note now belongs to the new topic.
        self.inbox("Rose pests.md", note("Rose pests", "Aphids and black spot attack rose bushes in spring. Prune "
                                         "infected canes with clean shears and take dead leaves from the shrub. "
                                         "Feed the roses with compost to keep them strong."))
        out = self.run_tool(MERGE, "--suggest")
        self.assertRegex(self.block(out, "Rose pests.md"), r"-> (FILE   in garden/roses|EXTEND)")

    def test_org_notes_are_placed_converted_and_recorded(self):
        self.inbox("Git tags.org", "#+TITLE: Git tags\n#+OPTIONS: toc:nil\n\n* Lightweight tags\n"
                   "A git tag names a commit in the repository. *Bold* is not a heading.\n\n"
                   "* Annotated tags\n:PROPERTIES:\n:ID: x\n:END:\nAn annotated tag stores a message and "
                   "the tagger. Push tags to the remote with git push --tags in the terminal.\n")
        plan_file = self.base / "work" / "plan.json"
        out = self.run_tool(MERGE, "--suggest", "--write-plan", plan_file)
        block = self.block(out, "Git tags.org")
        self.assertIn("-> FILE   in computing/git", block)
        self.assertIn("convert: Git tags.org is not Markdown", block)
        self.assertIn("--record 'Git tags.org' DESTINATION.md", block)
        markdown = self.base / "work" / "git-tags.md"
        self.assertEqual(json.loads(plan_file.read_text())[0]["sources"], [str(markdown)])
        # The editor writes the Markdown version; the plan then imports it.
        markdown.write_text(note("Git tags", "A git tag names a commit in the repository. An annotated tag "
                                 "stores a message and the tagger.", ("Lightweight tags", "Annotated tags")))
        self.run_tool(MERGE, "--plan", plan_file, "--apply")
        self.assertIn("## 2. Annotated tags", (self.root / "computing/git/git-tags.md").read_text())
        self.run_tool(MERGE, "--record", "Git tags.org", "computing/git/git-tags.md", "--apply")
        self.assertIn("MERGED Git tags.org -> computing/git/git-tags.md", self.run_tool(MERGE, "--scan"))
        self.assertTrue((self.tray / "Git tags.org").exists())

    def test_domain_options_only_name_a_new_domain(self):
        path = self.inbox("Rebase.md", note("Git rebase", "Rebase a branch onto main."))
        self.run_tool(MERGE, path, "--topic", "computing/rebasing", "--domain-title", "Computers",
                      "--apply", fails=True)

    def test_renumber_after_inserting_a_section_keeps_links(self):
        commits = self.root / "computing/git/git-commits.md"
        branches = self.root / "computing/git/git-branches.md"
        text = branches.read_text()
        branches.write_text(text.rstrip("\n") + "\n\nSee [[git-commits#3. Pitfalls|the pitfalls]] and "
                            "[[git-commits#2. Details|details]].\n")
        commits.write_text(commits.read_text() + "\nSee [[#3. Pitfalls|below]] and §3.\n")
        self.run_tool(KB, "order", "--apply")
        text = commits.read_text().replace("## 2. Details", "## 2. Amend\n\nFix the last commit.\n\n"
                                           "### 2.1 Reword\n\nChange the message.\n\n## 2. Details")
        commits.write_text(text)
        before = branches.read_text()
        preview = self.run_tool(KB, "renumber", commits)
        self.assertIn("2. Details  ->  3. Details", preview)
        self.assertIn("RELINK computing/git/git-branches.md", preview)
        self.assertIn("CHECK computing/git/git-commits.md", preview)
        self.assertEqual(branches.read_text(), before)
        self.run_tool(KB, "renumber", commits, "--apply")
        text = commits.read_text()
        for heading in ("## 1. Setup", "## 2. Amend", "### 2.1 Reword", "## 3. Details", "## 4. Pitfalls"):
            self.assertIn(heading, text)
        self.assertIn("[[#4. Pitfalls|", text)
        self.assertIn("[[git-commits#4. Pitfalls|", branches.read_text())
        self.assertIn("[[git-commits#3. Details|", branches.read_text())
        self.assertIn("RESULT: PASS", self.run_tool(KB, "check"))
        self.assertIn("No changes", self.run_tool(KB, "renumber", commits))


if __name__ == "__main__":
    unittest.main()
