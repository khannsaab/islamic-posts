"""Proves the checker says no. Run: python scripts/test_verify.py"""
import copy, json
import verify as v

q = json.loads((v.ROOT / "content/queue.json").read_text(encoding="utf-8"))["daily"]
had = next(i for i in q if i["type"] == "hadith")
part = next(i for i in q if "words" in i)


def blocked(name, item, prep=lambda: (lambda: None)):
    undo = prep()
    try:
        v.check(item)
        raise SystemExit(f"NOT BLOCKED: {name}")
    except v.SourceError as e:
        print("blocked:", name, "->", e)
    finally:
        undo()


def swap(old, new):
    def prep():
        d, k = v.quran()["ar1"], (39, 53)
        keep = d[k]
        assert old in keep
        d[k] = keep.replace(old, new, 1)
        return lambda: d.__setitem__(k, keep)
    return prep


e = lambda i, **k: {**copy.deepcopy(i), **k}
blocked("ayah that does not exist (3:815)", {"type": "ayah", "ref": "3:815"})
blocked("one letter changed in an ayah", {"type": "ayah", "ref": "39:53"}, swap("\u062d", "\u062c"))
blocked("one haraka changed in an ayah", {"type": "ayah", "ref": "39:53"}, swap("\u064f", "\u064e"))
blocked("right hadith, wrong number", e(had, ref="bukhari:6115"))
blocked("one word changed in a hadith", e(had, ar=had["ar"].replace("الْغَضَبِ", "الْخَوْفِ")))
blocked("invented English for a hadith", e(had, en="The strong man never gets angry"))
blocked("wrong Urdu for an excerpt", e(part, ur="یہ ترجمہ نہیں ہے"))
print("all wrong inputs were blocked")
