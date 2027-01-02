"""Checks that every long ayah cut into parts still has every word, in order. Run: python scripts/test_long.py"""
import json
import design, reel, verify

data = json.loads((verify.ROOT / "data/long_ayahs.json").read_text(encoding="utf-8"))
for ref in data:
    p = verify.ayah({"ref": ref})
    design.glyph_check(p)
    ps, d = reel.parts(p, ref)
    assert " ".join(x["ar"][0][0] for x in ps) == " ".join(p["ar"][0][0].split()), ref
    assert " ".join(x["ur"] for x in ps) == " ".join(p["ur"].split()), ref
    assert " ".join(x["en"] for x in ps) == " ".join(p["en"].split()), ref
    assert [bool(x["ar"][0][1]) for x in ps] == [False] * (len(ps) - 1) + [True], ref
    assert all(a < b for t in d["t"].values() for a, b in zip(t, t[1:])) and len(d["f"]) == len(ps) - 1, ref
print(len(data), "long ayahs: no word lost, added or moved")
