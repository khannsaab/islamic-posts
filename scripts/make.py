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
    return items[n % len(items)], group, len(items) - 1 - n % len(items)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ref"), a.add_argument("--check", action="store_true")
    a.add_argument("--second", action="store_true", help="second post of the day: skip the Friday list")
    a = a.parse_args()
    queue, cfg = read("content/queue.json"), read("config.json")
    state = read("state.json") if (ROOT / "state.json").exists() else {}

    if a.check:
        bad = 0
        for item in (i for g in queue.values() for i in g):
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
        design.card(p, item["style"], img, cfg.get("page_name", ""))

    caption = make_caption(item, p)
    (out / "caption.txt").write_text(caption + "\n", encoding="utf-8")
    note = ""
    if group and left < 8:
        note = f"\n> **{left} post(s) left** in the {group} list. After that it starts again from the first one. Add more in `content/queue.json`.\n"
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
