"""Plays the next 365 days, two posts a day, and checks for repeats. Run: python scripts/test_year.py"""
import collections, datetime, json
import make, verify

q, st = make.read("content/queue.json"), make.read("state.json")
day, posts = datetime.datetime.now(make.PKT) + datetime.timedelta(days=1), []
for _ in range(365):
    for second in (False, True):
        item, group, _left = make.pick(q, st, day, None, second)
        st[group] = st.get(group, 0) + 1
        cap = make.make_caption(item, verify.check(item))
        assert cap.count("#") == 5, item["ref"]
        posts.append((day.date(), item["type"], item["ref"], cap))
    day += datetime.timedelta(days=1)
ay = collections.Counter(p[2] for p in posts if p[1] == "ayah")
ot = collections.Counter(p[2] for p in posts if p[1] != "ayah")
print(len(posts), "posts until", posts[-1][0])
print("different ayah posts:", len(ay), "| repeated:", [r for r, n in ay.items() if n > 1])
print("hadith and duas:", len(ot), "different, shown at most", max(ot.values()), "times")
print("same caption used twice:", sum(n - 1 for n in collections.Counter(p[3] for p in posts).values()))
