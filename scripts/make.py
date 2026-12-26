"""Makes one post: check sources -> draw -> caption.

  python scripts/make.py              next post in the queue (Friday list on Fridays)
  python scripts/make.py --ref 2:152  one item from the queue, without moving the queue
  python scripts/make.py --check      only source-check the whole queue
"""
import argparse, json, os, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import design, verify

ROOT = verify.ROOT
PKT = timezone(timedelta(hours=5))
# Instagram allows at most 5 hashtags: 3 for the kind of post + 2 for its topic.
TAGS = {"ayah": ["quran", "quranverses", "islamicreminders"], "hadith": ["hadith", "sunnah", "islamicreminders"],
        "dua": ["dua", "duaoftheday", "islamicreminders"]}
KIND = {"ayah": "Quran ayah about", "hadith": "Hadith about", "dua": "Dua from the Quran for"}


def make_caption(item, p):
    """Hook first, then the text people search for, then the source, then 5 hashtags."""
    tags = list(dict.fromkeys(TAGS[item["type"]] + item.get("tags", []) + ["muslim", "deen"]))[:5]
    about = f'{KIND[item["type"]]} {item["topic"]}, with Urdu and English translation.\n\n' if item.get("topic") else ""
    return f'{item["caption"]}\n\n{about}📖 {p["label"]}\n\n' + " ".join("#" + t for t in tags)


read = lambda f: json.loads((ROOT / f).read_text(encoding="utf-8"))


def pick(queue, state, today, ref, second=False):
    if ref:
        found = [i for g in queue.values() for i in g if i["ref"] == ref]
        if not found:
            sys.exit(f"{ref} is not in content/queue.json")
        return found[0], None, 0
    group = "friday" if today.weekday() == 4 and queue["friday"] and not second else "daily"
    n = state.get(group, 0)
    items = queue[group]
    if group == "friday" and n >= len(items):    # Friday list used once: a new ayah with a Jummah greeting
        item, _, left = pick(queue, state, today, None, True)
        return item | {"caption": "Jummah Mubarak. " + item["caption"], "tags": ["jummah"] + item.get("tags", [])}, "daily", left
    if group == "daily" and n >= len(items):
        return auto(n - len(items), queue), group, 99
    return items[n % len(items)], group, len(items) - 1 - n % len(items)


def auto(n, queue):
    """Post number n after the hand-written list is finished: chosen and written by the workflow itself.

    Every 10th post is a hadith (or, when those are used, a dua or hadith from the queue). The rest go through all topics in turn, and
    no ayah comes back until the whole pool in content/auto.json has been used.
    """
    a = read("content/auto.json")
    if n % 10 == 9:
        rest = a["hadith"] + [i for i in queue["daily"] if i["type"] != "ayah"]
        item = dict(rest[n // 10 % len(rest)])
        first = item["caption"].split("\n\n")[0]                # same first line, another ending each time
        return item | {"caption": first + "\n\n" + a["endings"][n // 10 % len(a["endings"])]}
    k = n - n // 10
    # spread every topic evenly over the whole pool
    order = sorted((((d + .5) / len(t["refs"]), name, r, d) for name, t in a["topics"].items() for d, r in enumerate(t["refs"])))
    order = [(name, r, d) for _, name, r, d in order]
    lap, (name, ref, d) = k // len(order), order[k % len(order)]
    t = a["topics"][name]
    text = t["hooks"][(d + lap) % len(t["hooks"])] + "\n\n" + a["endings"][(k + lap) % len(a["endings"])]
    item = {"type": "ayah", "ref": ref, "style": ("book", "worn")[k % 2], "topic": t["topic"], "tags": t["tags"], "caption": text}
    if name == "dua":
        item |= {"type": "dua", "style": "red", "title": "A dua from the Quran", "topic": "every day"}
    return item


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ref"), a.add_argument("--check", action="store_true")
    a.add_argument("--second", action="store_true", help="second post of the day: skip the Friday list")
    a = a.parse_args()
    queue, cfg = read("content/queue.json"), read("config.json")
    state = read("state.json") if (ROOT / "state.json").exists() else {}

    if a.check:
        bad = 0
        pool = [{"type": "ayah", "ref": r} for t in read("content/auto.json")["topics"].values() for r in t["refs"]]
        for item in [i for g in queue.values() for i in g] + read("content/auto.json")["hadith"] + pool:
            try:
                p = verify.check(item)
                p["title"] = item.get("title", "")
                design.glyph_check(p)
                print("ok  ", p["label"])
            except Exception as e:
                bad += 1
                print("FAIL", item["ref"], "-", e)
        sys.exit(1 if bad else 0)

    today = datetime.now(PKT)
    item, group, left = pick(queue, state, today, a.ref, a.second)
    p = verify.check(item)                       # stops here if any source disagrees
    p["title"] = item.get("title", "")
    design.glyph_check(p)

    slug = item["ref"].replace(":", "-")
    out = ROOT / "posts" / f"{today:%Y-%m-%d}_{slug}"
    out.mkdir(parents=True, exist_ok=True)
    img = out / "post.png"
    if item["style"] == "book":
        shot = state.get("shot", 0)
        with tempfile.TemporaryDirectory() as t:
            design.page_texture(p, Path(t) / "page.png")
            subprocess.run([sys.executable, str(ROOT / "scripts/book.py"), f"{t}/page.png", str(img), str(shot)], check=True)
        state["shot"] = shot + 1
    else:
        try:
            design.card(p, item["style"], img, cfg.get("page_name", ""))
        except ValueError:                       # too long for the old page: the plain red one has more room
            p["title"] = p["title"] or "From the Quran"
            design.card(p, "red", img, cfg.get("page_name", ""))

    caption = make_caption(item, p)
    (out / "caption.txt").write_text(caption + "\n", encoding="utf-8")
    note = ""
    if group == "daily" and left < 8:
        note = f"\n> {left} hand-written post(s) left. After that I choose the ayahs and write the captions by myself.\n"
    repo, branch = os.environ.get("GITHUB_REPOSITORY", "you/islamic-posts"), os.environ.get("GITHUB_REF_NAME", "main")
    img_url = f"https://github.com/{repo}/blob/{branch}/posts/{out.name}/post.png?raw=true"
    issue = f"""![post]({img_url})

[Open the full image]({img_url})

### Caption (copy this)
```
{caption}
```

### Alt text (Advanced settings, helps blind people)
```
{p["en"]} {p["label"]}, in Arabic, Urdu and English.
```

### Source check
""" + "\n".join(f"- ✅ {c}" for c in p["checked"]) + f"""
- 🔗 Compare it yourself: {p["link"]}
{note}
### Before you post
- [ ] I read the Arabic and compared it with the link
- [ ] Posted on Instagram
"""
    (ROOT / "issue.md").write_text(issue, encoding="utf-8")
    (ROOT / "issue_title.txt").write_text(f"{today:%a %d %b}: {p['label']}", encoding="utf-8")
    if group:
        state[group] = state.get(group, 0) + 1
        (ROOT / "state.json").write_text(json.dumps(state, indent=1), encoding="utf-8")
    print(img)


if __name__ == "__main__":
    main()
