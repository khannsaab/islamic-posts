"""Source check. Every word on a post comes from here, never typed by hand.

Ayah  : Arabic must agree in two separate datasets (letters AND harakat).
        Urdu = Fateh Muhammad Jalandhari, English = Yusuf Ali.
Hadith: the Arabic wording must be found under the same number in one dataset and
        inside the same book in a second one. Urdu and English must match too.
Anything that fails raises SourceError, and no image is made.
"""
import json, re, unicodedata, urllib.request
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
H1 = "https://raw.githubusercontent.com/fawazahmed0/hadith-api/1/editions/{}-{}.json"
H2 = "https://raw.githubusercontent.com/AhmedBaset/hadith-json/main/db/by_book/the_9_books/{}.json"
# Sahih Muslim is off: this dataset numbers it differently from Sunnah.com, so links would be wrong.
BOOKS = {"bukhari": "Sahih al-Bukhari"}


class SourceError(Exception):
    pass


def _load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


# Faults found in the published translation files. Every fix only removes text that belongs to another
# ayah or was written twice (or puts back a lost letter name); no wording is changed.
CUT = [("en", (2, 282), " If ye are on a journey", "after"),            # 2:283 was joined to 2:282
       ("en", (14, 24), ",- of its Lord. So Allah", "after"),          # end of 14:25 was joined
       ("ur", (11, 108), "اور جو نیک بخت ہوں گے وہ", "before"),         # 11:107 was joined
       ("ur", (9, 111), " بھی ہیں۔ یہ تورات", "twice")]
LOST_A = [(2, 1), (3, 1), (10, 1), (11, 1), (12, 1), (13, 1), (14, 1), (15, 1), (29, 1), (30, 1), (31, 1), (32, 1)]


def repair(q):
    for lang, k, mark, how in CUT:
        t = q[lang][k]
        if mark not in t:
            raise SourceError(f"the {lang} text of {k[0]}:{k[1]} is not what was checked")
        i = t.index(mark)
        q[lang][k] = {"after": t[:i], "before": t[i:], "twice": t[:i] + t[i:].replace(" بھی ہیں۔", "۔", 1)}[how]
    for k in LOST_A:
        if q["en"][k].startswith("L. "):
            q["en"][k] = "A. " + q["en"][k]
    return q


@lru_cache
def quran():
    s1 = _load("quran_source1.json")
    by = lambda f: {(x["chapter"], x["verse"]): x["text"] for x in _load(f)["quran"]}
    return repair({
        "ar1": {(s["id"], v["id"]): v["text"] for s in s1 for v in s["verses"]},
        "ar2": by("quran_source2.json"),
        "ur": by("urdu_jalandhari.json"),
        "en": by("english_yusufali.json"),
        "names": {s["id"]: (s["name"], s["transliteration"]) for s in s1},
    })


@lru_cache
def _remote(url):
    CACHE.mkdir(exist_ok=True)
    f = CACHE / re.sub(r"\W+", "_", url)
    if not f.exists():
        with urllib.request.urlopen(url, timeout=120) as r:
            f.write_bytes(r.read())
    return json.loads(f.read_text(encoding="utf-8"))


# The two datasets store the same mark with different codes. These pairs are the same mark.
_SAME = str.maketrans({"\u06e1": "\u0652", "\u08f0": "\u064b", "\u08f1": "\u064c", "\u08f2": "\u064d",
                       "\u0657": "\u064b", "\u065e": "\u064c", "\u0656": "\u064d", "\u06cc": "\u064a", "\u0649": "\u064a"})
_DROP = re.compile("[\u06d6-\u06dc\u06de\u06e9\u06dd\u0640\u200b-\u200f\ufeff\u00a0\\s\u0660-\u0669]")


def strict(t):
    """Letters + harakat, without spaces and pause signs, marks in a fixed order."""
    t = _DROP.sub("", unicodedata.normalize("NFD", t)).translate(_SAME)
    out, marks = "", ""
    for c in t:
        if unicodedata.category(c) == "Mn":
            marks += c
        else:
            out += "".join(sorted(marks)) + c
            marks = ""
    return out + "".join(sorted(marks))


def letters(t):
    """Bare letters only (used to search inside hadith text)."""
    t = unicodedata.normalize("NFD", t.replace("\ufdfa", ""))
    return "".join(c for c in t if "\u0621" <= c <= "\u064a" and c != "\u0640")


def from_source(part, full):
    """Return the excerpt exactly as the source writes it, harakat included."""
    want, have, pos = letters(part), "", []
    for i, c in enumerate(full):
        if letters(c):
            have += letters(c)
            pos.append(i)
    if len(have) != len(pos):
        raise SourceError("cannot line up the hadith text")
    a = have.index(want)
    b = pos[a + len(want) - 1] + 1
    while b < len(full) and unicodedata.category(full[b]) == "Mn":
        b += 1
    return " ".join(re.sub("[\u200b-\u200f\".]", "", full[pos[a]:b]).split())


def squash(t):
    return re.sub(r"\s+", " ", t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')).strip()


_ASKS = re.compile(r"^(?:and |but )?(?:which of|then which of|why |then why |do (?:they|ye)\b|did (?:ye|he|we)\b|are ye|is not|have we not|"
                   r"has he not|who is he |does man|how then|will ye|then will ye|can ye|what is the life|is there |and who despairs)", re.I)


def ask(t):
    """The English dataset drops the last question mark. Put it back when the last clause is a question."""
    t = squash(t).rstrip(" .,:;-")
    last = re.split(r"(?<=[.!?:])\s+", t)[-1].lstrip("\"“(")
    return t + "?" if t and t[-1] not in "?!\"" and _ASKS.match(last) else t


def tidy_en(t):
    """Typography only: curly quotes, closing marks, capital first letter. No word is changed."""
    t = squash(t).rstrip(" .,:;").replace(",-", ",").replace(";-", ";")
    first = t.find('"')
    if first > 0 and not t[first - 1].isspace() and t[first - 1] != "(":
        t = '"' + t                                  # opening quote sits in the ayah before
    if t.count('"') % 2:
        t += '."' if t[-1] not in ".!?" else '"'
    elif not re.search(r'[.!?]"?$', t):
        t += "."
    t = re.sub(r'(^|[\s(])"', r"\1“", t).replace('"', "”").replace("'", "’")
    return t[0].upper() + t[1:]


def tidy_ur(t):
    # Only a bracket that opens the text, and the added "(اور)", are left out. Others stay as printed.
    t = re.sub(r"^\s*\([^)]*\)\s*", "", squash(t))
    t = t.replace("ہ\u0674", "\u06c2").replace("\u0674", "\u0654")       # same letter, in the form the font can draw
    return re.sub(r"\(اور\)\s*", "", t).strip()


def ayah(item):
    q = quran()
    m = re.fullmatch(r"(\d+):(\d+)(?:-(\d+))?", item["ref"])
    if not m:
        raise SourceError(f"bad ayah reference {item['ref']}")
    s, a, b = int(m[1]), int(m[2]), int(m[3] or m[2])
    keys = [(s, n) for n in range(a, b + 1)]
    for k in keys:
        if k not in q["ar1"]:
            raise SourceError(f"Quran {k[0]}:{k[1]} does not exist")
        if strict(q["ar1"][k]) != strict(q["ar2"][k]):
            raise SourceError(f"the two Arabic sources differ at {k[0]}:{k[1]}")
    clean = lambda t: " ".join(t.replace("\u06de", "").replace("\u06e9", "").split())
    ar = [(clean(q["ar1"][k]), k[1]) for k in keys]
    ur, en = "۔ ".join(tidy_ur(q["ur"][k]).rstrip("۔ ") for k in keys).replace("؟۔", "؟"), ". ".join(ask(q["en"][k]) for k in keys).replace("?. ", "? ")
    part = "words" in item
    if part:                                   # an excerpt: word positions, so it cannot be mistyped
        if len(keys) > 1:
            raise SourceError("an excerpt must come from one ayah")
        i, j = item["words"]
        ar = [(re.sub("[\u06d6-\u06dc]+$", "", " ".join(ar[0][0].split()[i:j + 1])), None)]
        for lang, full in (("ur", ur), ("en", en)):
            if squash(item[lang]) not in squash(full):
                raise SourceError(f"{lang} excerpt is not in the published translation of {item['ref']}")
        ur, en = squash(item["ur"]), item["en"]
    name_ar, name_en = q["names"][s]
    return {"ar": ar, "ur": ur, "en": tidy_en(en), "surah_ar": "سورة " + name_ar,
            "label": f"{name_en} {item['ref']}" + (" (part)" if part else ""),
            "link": f"https://quran.com/{s}/{a}" + (f"-{b}" if b > a else ""),
            "checked": ["Arabic: same letters and harakat in two datasets",
                        "Urdu: Fateh Muhammad Jalandhari", "English: Abdullah Yusuf Ali"]}


def hadith(item):
    book, num = item["ref"].split(":")
    if book not in BOOKS:
        raise SourceError(f"only {', '.join(BOOKS)} are allowed")
    want = {"ara": item["ar"], "urd": item["ur"], "eng": item["en"]}
    for lang, text in want.items():
        hit = [h["text"] for h in _remote(H1.format(lang, book))["hadiths"] if str(h["hadithnumber"]) == num]
        if not hit:
            raise SourceError(f"{book} {num} not found ({lang})")
        norm = letters if lang == "ara" else squash
        if not norm(text) or norm(text) not in norm(hit[0]):
            raise SourceError(f"{lang} wording is not in {book} {num}")
        if lang == "ara":
            ar = from_source(text, hit[0])
    second = [h["arabic"] for h in _remote(H2.format(book))["hadiths"] if letters(item["ar"]) in letters(h["arabic"])]
    if not second:
        raise SourceError(f"{book} {num} not confirmed by the second dataset")
    return {"ar": [(ar, None)], "ur": item["ur"].replace("( ", "(").replace(" )", ")"), "en": tidy_en(item["en"]), "surah_ar": "",
            "label": f"{BOOKS[book]} {num}", "link": f"https://sunnah.com/{book}:{num}",
            "checked": [f"Arabic: found in {BOOKS[book]} {num}, and again in a second dataset",
                        "Urdu and English: match the published translation"]}


def check(item):
    return (hadith if item["type"] == "hadith" else ayah)(item)
