# kb-note — a Claude skill for the Quartz notes

After solving a problem with Claude, say **/kb-note** (or "save what we learned to my
notes"). Claude collects what was learned, finds where it belongs in
`~/Dropbox/quartz/content`, shows you a plan, writes the English and Chinese notes, updates
`index.md` and Overview notes, and runs a check until links, anchors, images, EN/ZH pairs
and "nothing was lost" all pass.

## Install (once per computer)

The skill lives in the Quartz repo, so Dropbox and git keep it in sync. Link it into
Claude Code's personal skills folder, which makes it available in every project:

```bash
mkdir -p ~/.claude/skills
ln -s ~/Dropbox/quartz/tools/kb-note ~/.claude/skills/kb-note
```

Start a new Claude Code session; `/kb-note` appears in the `/` menu.

Optional, to skip permission prompts when Claude works on the notes from another project,
add the vault to `~/.claude/settings.json`:

```json
{ "permissions": { "additionalDirectories": ["~/Dropbox/quartz"] } }
```

(Or, for one session: `/add-dir ~/Dropbox/quartz`.)

## Files

| File                      | Purpose                                                                                               |
|---------------------------|-------------------------------------------------------------------------------------------------------|
| `SKILL.md`                | The workflow Claude follows: collect → snapshot → place → plan → write EN/ZH → index → check → report |
| `references/style.md`     | House style, taken from the existing notes                                                            |
| `references/templates.md` | EN note, ZH note, index.md and plan skeletons                                                         |
| `scripts/kb.py`           | Helper, Python 3 standard library only                                                                |

## The helper on its own

```bash
KB=~/Dropbox/quartz/tools/kb-note/scripts/kb.py
python3 $KB map                         # folders, indexes, EN notes
python3 $KB map --folder Ceph --sections
python3 $KB find "cephx" "keyring"      # who already covers a topic
python3 $KB name My_New_Note diagram.svg
python3 $KB check                       # whole vault
python3 $KB snapshot                    # before editing by hand …
python3 $KB check --baseline            # … then: new problems + lost content only
```

`check` follows Quartz's `shortest` link resolution: bare names must be unique, anchors
are compared the way Quartz slugs headings (github-slugger), ZH notes need
`unlisted: true`, every note needs its partner and a language line, and every EN note must
be listed in an `index.md` or Overview note. With `--baseline` it reports only problems
that are new since the snapshot and lists code lines, inline code, URLs, numbers and images
that no longer appear in any note of the same language.

Set `KB_ROOT` to use another vault.
