"""Suggest where a new note belongs, from the collection as it is now.

Every note, topic and domain gets a word profile (TF-IDF over the title, the
headings and the text). A new note is compared with all of them, and one of
four placements is suggested:

  EXTEND  its main subject is the subject of one existing note: add the new
          material to that note (and its translation);
  FILE    it is a new aspect of an existing topic: a new file in domain/topic;
  TOPIC   it belongs to a domain but to none of its topics: domain/new-topic;
  DOMAIN  it belongs to no domain: new-domain/new-topic.

The thresholds are measured on the vault itself, by treating each published
note as if it were arriving now (leave-one-out). They therefore follow the
collection as it grows. The measurement is cached per vault state. The editor
still reads the candidates and makes the final decision.
"""

from collections import Counter, defaultdict
import hashlib
import json
import math
import os
import posixpath
import re

import kb
import reading

VERSION = 7

# Words that say nothing about the subject of a technical note.
STOP = set("""
a about above after again against all also am an and any are as at be because been
before being below between both but by can cannot could did do does doing down during
each either else few for from further get gets got had has have having here how if in
into is it its itself just less like may me might more most much must my need no nor
not now of off on once one only or other our out over own per same see shall she
should so some such than that the their them then there these they this those through
to too two under until up upon use used uses using very via was we well were what when
where which while who whom why will with within without would yes yet you your
first second third next last new note notes example examples section sections step
steps show shows shown make makes made work works way ways part parts set sets eg ie
etc every many several three four five six
""".split())
# Title words that name a kind of note rather than its subject.
GENERIC = set("""
overview introduction intro basic basics guide tip tips setup usage reference handbook
cheatsheet cheat sheet summary practice concept concepts fundamental fundamentals lab labs
common quick start getting started advanced understanding notes
""".split())

LATIN = re.compile(r"[a-z][a-z0-9]*(?:[+#]+|(?:[._-][a-z0-9]+)*)")
HAN = re.compile(r"[㐀-鿿]+")
CODE = re.compile(rf"^(?:{reading.NEW}|{reading.ROMAN})$", re.I)
WIKI = re.compile(r"!?\[\[([^\[\]|]*)(?:\|([^\[\]]*))?\]\]")
MDLINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
URL = re.compile(r"https?://\S+")
FENCE = re.compile(r"^\s*(```|~~~)")


def stem(word):
    if len(word) > 4 and not re.search(r"[0-9+#._-]", word):
        for suffix, repl in (("ies", "y"), ("sses", "ss"), ("ches", "ch"), ("shes", "sh"), ("xes", "x")):
            if word.endswith(suffix):
                return word[: -len(suffix)] + repl
        if word.endswith("s") and not word.endswith(("ss", "us", "is")):
            return word[:-1]
    return word


def words(text, generic=False):
    """Latin words (lowercase, light stemming) and Chinese character pairs."""
    text = URL.sub(" ", WIKI.sub(lambda m: m[2] or posixpath.basename(m[1] or ""), text))
    text = MDLINK.sub(r"\1", text)
    out = []
    for w in LATIN.findall(text.lower()):
        w = w.strip("._-")
        if len(w) > 1 and w not in STOP and not CODE.match(w) and not (generic and w in GENERIC):
            out.append(stem(w))
    for run in HAN.findall(text):
        out.extend(run[i:i + 2] for i in range(len(run) - 1))
    return out


def title_of(doc):
    title = doc.fm.get("title")
    if not isinstance(title, str) or not title:
        first = next((h for h in doc.headings if h[1] == 1), None)
        title = first[2] if first else ""
    return reading.bare(title)


def profiles(doc, start=None, end=None):
    """Weighted words of the whole text and of its subject (title and headings)."""
    body, subject = Counter(), Counter()
    title = title_of(doc) if start is None else ""
    body.update({w: 3 for w in words(title)})
    subject.update({w: 3 for w in words(title, generic=True)})
    nav = start is None
    fenced = False
    headings = {line: (level, text) for line, level, text, _ in doc.headings}
    lines = doc.lines[(start or doc.body_start):end]
    for i, line in enumerate(lines, (start or doc.body_start) + 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if not line.strip():
            continue
        if nav and not fenced and "[[" in line and not WIKI.sub("", line).strip(" ·|-"):
            continue  # the language and topic switch at the top of a note
        nav = False
        if i in headings and not fenced:
            level, text = headings[i]
            text = kb.strip_num(text)
            if level == 1 and start is None and reading.bare(text) == title:
                continue
            body.update({w: 2 for w in words(text)})
            if level <= 3:
                subject.update({w: 2 if level <= 2 else 1 for w in words(text, generic=True)})
        else:
            body.update(words(line))
    return body, subject


def norm(vec):
    size = math.sqrt(sum(x * x for x in vec.values()))
    return {k: x / size for k, x in vec.items()} if size else {}


def dot(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(k, 0.0) for k, x in a.items())


def lead(scores):
    """How far the best score is ahead of the second (a ratio)."""
    top = sorted(scores.values(), reverse=True)[:2]
    if not top or top[0] <= 0:
        return 1.0
    return top[0] / max(top[1], 1e-3) if len(top) > 1 else 10.0


def quantile(values, q):
    values = sorted(values)
    if not values:
        return None
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def split(positive, negative, fallback):
    """The threshold that best separates two samples (balanced accuracy)."""
    if len(positive) < 5 or len(negative) < 5:
        return fallback
    best = (-1.0, fallback)
    below = None
    for t in sorted(set(positive) | set(negative)):
        score = (sum(p >= t for p in positive) / len(positive)
                 + sum(n < t for n in negative) / len(negative))
        if score > best[0]:
            # Midway between neighbouring samples leaves a margin on both sides.
            best = (score, t if below is None else (below + t) / 2)
        below = t
    return best[1]


class Group:
    """The summed profile of several notes, so that a few can be left out cheaply."""

    def __init__(self, vectors):
        self.total = {}
        for vec in vectors:
            for k, x in vec.items():
                self.total[k] = self.total.get(k, 0.0) + x
        self.size2 = sum(x * x for x in self.total.values())

    def cos(self, vec, removed=None):
        if not removed:
            return dot(vec, self.total) / math.sqrt(self.size2) if self.size2 > 1e-12 else 0.0
        size2 = self.size2 - 2 * dot(removed, self.total) + sum(x * x for x in removed.values())
        if size2 <= 1e-9:
            return 0.0
        return (dot(vec, self.total) - dot(vec, removed)) / math.sqrt(size2)


def summed(vectors):
    out = {}
    for vec in vectors:
        for k, x in vec.items():
            out[k] = out.get(k, 0.0) + x
    return out


def language(doc):
    """zh for a Chinese note (by suffix, or mostly Chinese text), otherwise en."""
    if doc.lang:
        return doc.lang.lower()
    text = doc.text[:20000]
    han = len(re.findall(r"[㐀-鿿]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    return "zh" if han > 0.3 * (han + latin / 4) and han > 20 else "en"


class Space:
    """Notes, topics and domains of one language, as sums of note vectors."""

    def __init__(self, notes):
        self.notes = notes
        self.topic_notes = defaultdict(list)
        for rel in sorted(notes):
            self.topic_notes[posixpath.dirname(rel)].append(rel)
        self.domain_topics = defaultdict(list)
        for topic in self.topic_notes:
            self.domain_topics[topic.split("/")[0]].append(topic)
        self.topics = {t: Group(notes[r] for r in rels) for t, rels in self.topic_notes.items()}
        self.domains = {d: Group(notes[r] for t in ts for r in self.topic_notes[t])
                        for d, ts in self.domain_topics.items()}

    def scores(self, vec, exclude=()):
        """Similarity to each note, topic and domain, leaving out excluded notes.

        A topic or domain is close if it is close as a whole or through one of
        its notes, so both count equally.
        """
        exclude = set(exclude)
        notes = {rel: dot(vec, v) for rel, v in self.notes.items() if rel not in exclude}
        topics = {}
        for topic, rels in self.topic_notes.items():
            kept = [r for r in rels if r not in exclude]
            if not kept:
                continue
            removed = summed(self.notes[r] for r in rels if r in exclude)
            topics[topic] = 0.5 * self.topics[topic].cos(vec, removed) + 0.5 * max(notes[r] for r in kept)
        domains = {}
        for domain, ts in self.domain_topics.items():
            kept = [t for t in ts if t in topics]
            if not kept:
                continue
            removed = summed(self.notes[r] for t in ts for r in self.topic_notes[t] if r in exclude)
            domains[domain] = 0.5 * self.domains[domain].cos(vec, removed) + 0.5 * max(topics[t] for t in kept)
        return notes, topics, domains


class Placement:
    """Word profiles of every note, topic and domain in the vault."""

    def __init__(self, vault, cache=True):
        self.vault = vault
        bags, self.lang = {}, {}
        for rel, doc in vault.docs.items():
            if doc.name != "index" and rel.count("/") == kb.TOPIC_DEPTH:
                bags[rel] = profiles(doc)
                self.lang[rel] = language(doc)
        df = Counter()
        for body, _ in bags.values():
            df.update(body.keys())
        n = len(bags) or 1
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
        self.default_idf = math.log(n + 1) + 1
        self.notes = {rel: self.vector(body) for rel, (body, _) in bags.items()}
        self.subjects = {rel: self.vector(subject) for rel, (_, subject) in bags.items()}
        # The words of each topic's title, such as {"docker"} for III-B Docker.
        self.topic_words = {}
        for rel, doc in vault.docs.items():
            if doc.name == "index" and rel.count("/") == kb.TOPIC_DEPTH:
                self.topic_words[posixpath.dirname(rel)] = frozenset(words(title_of(doc), generic=True))
        self.spaces = {}
        for lang in ("en", "zh"):
            notes = {r: v for r, v in self.notes.items() if self.lang[r] == lang}
            if notes:
                self.spaces[lang] = Space(notes)
        self.records = []
        self.thresholds, self.samples = self.load(cache)
        self.records = self.samples.get("evaluation", {}).get("records", [])

    def vector(self, bag):
        return norm({w: (1 + math.log(c)) * self.idf.get(w, self.default_idf) for w, c in bag.items() if c > 0})

    def space(self, lang):
        """Chinese notes are compared with Chinese notes when there are enough of them."""
        if lang in self.spaces and len(self.spaces[lang].notes) >= 10:
            return lang, self.spaces[lang]
        return "en", self.spaces.get("en") or next(iter(self.spaces.values()))

    def family(self, rel):
        """A note and its translation count as one when measuring the vault."""
        doc = self.vault.docs[rel]
        if not doc.stem:
            return {rel}
        folder = posixpath.dirname(rel)
        return {r for r in (f"{folder}/{doc.stem}_en.md", f"{folder}/{doc.stem}_zh.md") if r in self.notes}

    def calibrate(self):
        """Treat each published note as new and record how close its real home looks.

        Each note is measured whole and shortened to its introduction and first
        section, since new notes are often short.
        """
        thresholds, samples = {}, {}
        for lang, space in self.spaces.items():
            s = {k: [] for k in ("aspect", "subject", "topic_in", "topic_new", "lead_in", "lead_new", "domain_in", "domain_new")}
            for rel in sorted(space.notes):
                doc = self.vault.docs[rel]
                family = self.family(rel)
                topic = posixpath.dirname(rel)
                domain = topic.split("/")[0]
                others = [dot(self.subjects[rel], self.subjects[r]) for r in space.notes if r not in family]
                if others:
                    # Two published notes never share a main subject.
                    s["subject"].append(max(others))
                variants = [self.notes[rel]]
                heads = [line for line, level, *_ in doc.headings if level == 2]
                if len(heads) >= 2:
                    variants.append(self.vector(profiles(kb.Doc(rel, "\n".join(doc.lines[:heads[1] - 1])))[0]))
                gone_topic = space.topic_notes[topic]
                gone_domain = [r for t in space.domain_topics[domain] for r in space.topic_notes[t]]
                for vec in variants:
                    # A new aspect: its topic is there, the note itself is not yet.
                    notes, topics, _ = space.scores(vec, family)
                    if topic in topics:
                        s["topic_in"].append(topics[topic])
                        s["aspect"].append(max(notes[r] for r in space.topic_notes[topic] if r in notes))
                        s["lead_in"].append(lead(topics))
                    # A new topic: its whole topic is missing, its domain is not.
                    _, topics, domains = space.scores(vec, gone_topic)
                    if topics:
                        s["topic_new"].append(max(topics.values()))
                        s["lead_new"].append(lead(topics))
                    if domain in domains:
                        s["domain_in"].append(domains[domain])
                    # A new domain: nothing of its domain is there yet.
                    _, _, domains = space.scores(vec, gone_domain)
                    if domains:
                        s["domain_new"].append(max(domains.values()))
            q = quantile
            thresholds[lang] = {
                # Text closer to one note than nearly any two notes of a topic are.
                "extend": max(q(s["aspect"], 0.95) or 0.5, 0.3),
                # A title and headings closer than nearly any two notes' subjects.
                "subject": max(q(s["subject"], 0.95) or 0.4, 0.25),
                # Closer to a topic than a note of a missing topic usually is.
                "topic": split(s["topic_in"], s["topic_new"], 0.2),
                # Or far ahead of the second topic, as a note of a missing topic
                # rarely is (one in ten), while still near the topic.
                "lead": max(q(s["lead_new"], 0.9) or 2.0, 1.5),
                "topic_low": q(s["topic_in"], 0.05) or 0.1,
                # A new domain only when the note is farther from every domain than
                # nine in ten published topics are from their own domain.
                "domain": min(split(s["domain_in"], s["domain_new"], 0.15), q(s["domain_in"], 0.1) or 0.08),
                "samples": len(s["topic_in"]),
            }
            samples[lang] = {k: [round(x, 4) for x in v] for k, v in s.items()}
        return thresholds, samples

    def fingerprint(self):
        h = hashlib.sha256(str(VERSION).encode())
        for rel in sorted(self.notes):
            h.update(rel.encode() + b"\0" + self.vault.docs[rel].text.encode() + b"\0")
        return h.hexdigest()

    def load(self, cache):
        """Calibrate once per vault state; the result is kept in .quartz-cache."""
        path = self.vault.root.parent / ".quartz-cache" / f"placement-{self.vault.root.name}.json"
        key = self.fingerprint()
        if cache and path.is_file() and not path.is_symlink():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if data.get("key") == key:
                    return data["thresholds"], data["samples"]
            except (ValueError, KeyError, OSError):
                pass
        thresholds, samples = self.calibrate()
        self.thresholds = thresholds
        samples["evaluation"] = self.evaluate()
        if cache:
            folder = path.parent
            if folder.resolve() == folder and not folder.is_symlink():
                folder.mkdir(exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(dict(key=key, thresholds=thresholds, samples=samples)), encoding="utf-8")
                os.replace(tmp, path)
        return thresholds, samples

    # ------------------------------------------------------------------ suggestion

    def english(self, rel):
        doc = self.vault.docs[rel]
        if doc.lang == "ZH":
            twin = posixpath.join(posixpath.dirname(rel), doc.stem + "_en.md")
            return twin if twin in self.notes else rel
        return rel

    def sections(self, rel, vec):
        """The sections of a note ranked by how close they are to the new material."""
        doc = self.vault.docs[rel]
        heads = [(line, title) for line, level, title, _ in doc.headings if level == 2]
        ranked = []
        for i, (line, title) in enumerate(heads):
            end = heads[i + 1][0] - 1 if i + 1 < len(heads) else len(doc.lines)
            body, _ = profiles(doc, line - 1, end)
            ranked.append((round(dot(vec, self.vector(body)), 3), title))
        return sorted(ranked, key=lambda x: -x[0])

    def suggest(self, doc, exclude=()):
        """Where the note belongs. exclude leaves notes out, to test on the vault itself."""
        lang, space = self.space(language(doc))
        t = self.thresholds.get(lang) or next(iter(self.thresholds.values()))
        body, subject = profiles(doc)
        vec, subj = self.vector(body), self.vector(subject)
        notes, topics, domains = space.scores(vec, exclude)
        # One shared word is a coincidence, not a relation. Every published note
        # shares at least two with a note of its own domain, so this costs nothing
        # on the vault and keeps short, unrelated notes out of existing topics.
        for topic in list(topics):
            if all(len(vec.keys() & space.notes[r].keys()) < 2 for r in space.topic_notes[topic] if r in notes):
                del topics[topic]
        for domain in list(domains):
            if not any(tp in topics for tp in space.domain_topics[domain]):
                del domains[domain]
        ranked_notes = sorted(notes.items(), key=lambda x: -x[1])
        ranked_topics = sorted(topics.items(), key=lambda x: -x[1])
        ranked_domains = sorted(domains.items(), key=lambda x: -x[1])
        best_note, note_score = ranked_notes[0] if ranked_notes else (None, 0.0)
        best_topic, topic_score = ranked_topics[0] if ranked_topics else (None, 0.0)
        best_domain, domain_score = ranked_domains[0] if ranked_domains else (None, 0.0)
        subject_score, subject_note = max(((dot(subj, self.subjects[r]), r) for r in space.notes if r not in exclude),
                                          default=(0.0, None))

        reasons, target = [], None
        if best_note and note_score >= t["extend"]:
            target = best_note
            reasons.append(f"text {note_score:.2f} >= {t['extend']:.2f} like a part of {self.english(best_note)}")
        elif (subject_note == best_note and subject_score >= t["subject"]
              and posixpath.dirname(best_note) == best_topic and topic_score >= t["topic"]):
            # The title and headings name the subject of the closest note in
            # the closest topic.
            target = best_note
            reasons.append(f"title and headings {subject_score:.2f} >= {t['subject']:.2f} name the subject of {self.english(best_note)}")
        ahead = lead(topics)
        # A title that names one of the closest topics ("Docker Compose" and
        # III-B Docker) places the note there. On the vault itself this
        # misleads for about one note in fifty.
        heading = frozenset(words(title_of(doc), generic=True))
        named = [tp for tp, _ in ranked_topics[:3] if any(r not in exclude for r in space.topic_notes[tp])
                 if self.topic_words.get(tp) and self.topic_words[tp] <= heading and topics[tp] >= t["topic_low"]]
        if target:
            action = "EXTEND"
            rule, key = ("extend", note_score) if note_score >= t["extend"] else ("subject", subject_score)
        elif named:
            best_topic, topic_score = named[0], topics[named[0]]
            action, rule, key = "FILE", "named", topic_score
            reasons.append(f"the title names the topic, which is among the closest ({topic_score:.2f})")
        elif best_topic and topic_score >= t["topic"]:
            action, rule, key = "FILE", "topic", topic_score
            reasons.append(f"topic {topic_score:.2f} >= {t['topic']:.2f}")
        elif best_topic and ahead >= t["lead"] and topic_score >= t["topic_low"]:
            action, rule, key = "FILE", "lead", topic_score
            reasons.append(f"topic {topic_score:.2f} leads the next by x{ahead:.1f} >= x{t['lead']:.1f}")
        elif best_domain and domain_score >= t["domain"]:
            action, rule, key = "TOPIC", "new-topic", topic_score
            reasons.append(f"best topic {topic_score:.2f} < {t['topic']:.2f}; domain {domain_score:.2f} >= {t['domain']:.2f}")
        else:
            action, rule, key = "DOMAIN", "new-domain", domain_score
            reasons.append(f"best domain {domain_score:.2f} < {t['domain']:.2f}")

        def near(value, limit):
            return abs(value - limit) <= 0.15 * limit + 0.02

        # A near miss on either side of a threshold, or a close second topic,
        # is worth a look before deciding.
        alternatives = []
        if action != "EXTEND" and best_note and (near(note_score, t["extend"]) or
                                                 (subject_note == best_note and near(subject_score, t["subject"]))):
            alternatives.append(("EXTEND", self.english(best_note)))
        # Topics nearly as close as the best one, those in the closest domain first.
        rivals = [tp for tp, v in ranked_topics[:4] if v >= 0.85 * topic_score]
        rivals.sort(key=lambda tp: (tp.split("/")[0] != best_domain, -topics[tp]))
        if action == "FILE":
            alternatives += [("FILE", tp) for tp in rivals if tp != best_topic]
        elif action == "EXTEND":
            alternatives += [("FILE", tp) for tp in rivals]
        elif action == "TOPIC":
            # Filing versus a new topic is the least certain choice; always show
            # the closest topics.
            alternatives += [("FILE", tp) for tp in rivals[:2]]
        if action == "FILE" and near(topic_score, t["topic"]):
            alternatives.append(("TOPIC", best_domain))
        if action == "TOPIC" and near(domain_score, t["domain"]):
            alternatives.append(("DOMAIN", None))
        if action == "TOPIC" and len(ranked_domains) > 1 and ranked_domains[1][1] >= 0.85 * domain_score:
            alternatives.append(("TOPIC", ranked_domains[1][0]))
        if action == "DOMAIN" and best_domain and near(domain_score, t["domain"]):
            alternatives.append(("TOPIC", best_domain))

        topic = posixpath.dirname(target) if target else best_topic
        shared = []
        if best_note:
            other = self.notes[target or best_note]
            shared = [w for w, _ in Counter({w: vec[w] * other[w] for w in vec.keys() & other.keys()}).most_common(6)]
        return dict(
            action=action,
            rule=rule,
            score=round(key, 4),
            confidence=self.confidence(rule, key),
            language=lang,
            reasons=reasons,
            alternatives=alternatives,
            target=self.english(target) if target else None,
            sections=self.sections(self.english(target), vec)[:2] if target else [],
            topic=topic if action in ("EXTEND", "FILE") else None,
            domain=(topic.split("/")[0] if action in ("EXTEND", "FILE") else best_domain if action == "TOPIC" else None),
            after=self.after(space, vec, best_topic) if action == "FILE" else None,
            notes=[(self.english(r), round(s, 3)) for r, s in ranked_notes[:3]],
            topics=[(r, round(s, 3)) for r, s in ranked_topics[:3]],
            domains=[(r, round(s, 3)) for r, s in ranked_domains[:3]],
            shared=shared,
        )

    def evaluate(self):
        """Place each published note again as if it were new.

        With its topic present, the right answer is that topic. With its topic
        removed, it is a new topic in the same domain. With its whole domain
        removed, a new domain is right, but a new topic in a neighbouring domain
        can be right too, so only new-domain answers are kept from that case.
        Each answer is kept with its rule and score to estimate confidence.
        """
        right_topic = new_topic = new_domain = n = 0
        records = []
        seen = set()
        for rel in sorted(self.notes):
            doc = self.vault.docs[rel]
            if rel in seen or self.lang[rel] not in self.spaces:
                continue
            family = self.family(rel)
            seen |= family
            n += 1
            space = self.spaces[self.lang[rel]]
            topic = posixpath.dirname(rel)
            domain = topic.split("/")[0]
            s = self.suggest(doc, family)
            ok = s["action"] in ("FILE", "EXTEND") and s["topic"] == topic
            right_topic += ok
            records.append([s["rule"], s["score"], int(ok)])
            s = self.suggest(doc, set(space.topic_notes[topic]) | family)
            if len(space.domain_topics[domain]) > 1:
                ok = s["action"] == "TOPIC" and s["domain"] == domain
            else:
                ok = s["action"] == "DOMAIN"
            new_topic += s["action"] in ("TOPIC", "DOMAIN")
            records.append([s["rule"], s["score"], int(ok)])
            gone = {r for t in space.domain_topics[domain] for r in space.topic_notes[t]}
            s = self.suggest(doc, gone | family)
            new_domain += s["action"] == "DOMAIN"
            if s["action"] == "DOMAIN":
                records.append([s["rule"], s["score"], 1])
        n = n or 1
        return dict(notes=n, own_topic=round(right_topic / n, 3), new_topic=round(new_topic / n, 3),
                    new_domain=round(new_domain / n, 3), records=records)

    def confidence(self, rule, score, k=25, least=8):
        """How often the closest re-placements of the vault's own notes by the
        same rule were right, or None when the vault offers too few of them."""
        alike = [ok for _, ok in sorted((abs(s - score), ok) for r, s, ok in self.records if r == rule)[:k]]
        if len(alike) < least:
            return None
        rate = sum(alike) / len(alike)
        return dict(rate=round(rate, 2), of=len(alike), level="high" if rate >= 0.85 else "medium" if rate >= 0.6 else "low")

    def after(self, space, vec, topic):
        """The closest file in the topic: the new note usually reads well after it."""
        rels = space.topic_notes.get(topic, [])
        return self.english(max(rels, key=lambda r: dot(vec, space.notes[r]))) if rels else None
