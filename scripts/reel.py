"""Recitation reel: your video + a reciter + checked ayahs as subtitles (1080 x 1920).

python scripts/reel.py --video videos/sky.mp4 --ref 94:1-8 --reciter yasser-al-dosari --out reel.mp4 [--forward 2]
--forward : shot numbers that must never play backwards (people walking, cars)
--audio   : use your own audio file instead of --reciter (ayah times are then found from the pauses)
Bismillah is added by itself when the reel starts at ayah 1.
"""
import argparse, html, os, re, subprocess, tempfile, urllib.error, urllib.request
from pathlib import Path
import cv2, numpy as np
from playwright.sync_api import sync_playwright
import design, verify

FPS = 30
# One file per ayah, from Quran Foundation's audio host. Files are used for the render and then deleted.
AUDIO = os.environ.get("RECITER_BASE", "https://mirrors.quranicaudio.com/everyayah")
RECITERS = {
    "yasser-al-dosari": ("Yasser Al-Dosari", "Yasser_Ad-Dussary_128kbps"),
    "alafasy": ("Mishary Rashid Alafasy", "Alafasy_128kbps"),
    "al-minshawi": ("Muhammad Siddiq Al-Minshawi", "Minshawy_Murattal_128kbps"),
    "abdul-basit": ("Abdul Basit Abdus Samad", "Abdul_Basit_Murattal_192kbps"),
    "al-husary": ("Mahmoud Khalil Al-Husary", "Husary_128kbps"),
}


def sh(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("\n".join(l[:300] for l in r.stderr.splitlines()[-25:]))
    return r.stderr


def length(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))


def timings(audio, n):
    """Start and end of each ayah, from the n-1 longest pauses."""
    dur = length(audio)
    log = sh("ffmpeg", "-i", audio, "-af", "highpass=f=90,silencedetect=n=-30dB:d=0.2", "-f", "null", "-")
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    gaps = [(a, b) for a, b in zip(st, en) if a > 1.5 and b < dur - 1]
    first = max([b for a, b in zip(st, en) if a <= 1.5] or [0])
    last = next((a for a, b in zip(st, en) if b >= dur - 1), dur)
    if len(gaps) < n - 1:
        raise SystemExit(f"found {len(gaps)} pauses but need {n - 1}: set the times by hand")
    ranked = sorted(gaps, key=lambda g: g[0] - g[1])
    clear = len(gaps) == n - 1 or (ranked[n-2][1] - ranked[n-2][0]) > 1.3 * (ranked[n-1][1] - ranked[n-1][0])
    cut = sorted(ranked[:n - 1])
    return list(zip([first] + [b for _, b in cut], [a for a, _ in cut] + [last])), clear


def recite(reciter, refs, folder):
    """Download each ayah, join them, and return the audio with exact ayah times."""
    times, t, parts = [], 0.35, []
    for k, r in enumerate(refs):
        su, ay = map(int, r.split(":"))
        url = f"{AUDIO}/{RECITERS[reciter][1]}/{su:03}{ay:03}.mp3"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 islamic-posts"})
            data = urllib.request.urlopen(req, timeout=60).read()
        except (urllib.error.URLError, OSError) as e:
            raise SystemExit(f"could not get {r} by {RECITERS[reciter][0]}: {e}")
        Path(f"{folder}/a{k}.mp3").write_bytes(data)
        sh("ffmpeg", "-y", "-i", f"{folder}/a{k}.mp3", "-ar", "48000", "-ac", "2", f"{folder}/a{k}.wav")
        d = length(f"{folder}/a{k}.wav")
        times.append((t, t + d))
        t += d
        parts.append(f"file 'a{k}.wav'")
    Path(f"{folder}/list.txt").write_text("\n".join(parts))
    sh("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{folder}/list.txt", "-af", "adelay=350:all=1", f"{folder}/all.wav")
    return f"{folder}/all.wav", times


def shots(video):           # source is read as it is; phone clips at 30 fps play at normal speed
    c, prev, cuts, i = cv2.VideoCapture(str(video)), None, [0], 0
    while True:
        ok, f = c.read()
        if not ok:
            break
        s = cv2.resize(f, (90, 160)).astype(np.float32)
        if prev is not None and np.abs(s - prev).mean() > 18:
            cuts.append(i)
        prev, i = s, i + 1
    return list(zip(cuts, cuts[1:] + [i]))


def subtitle(items, folder):
    esc = design.sal
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1920})
        sd = "text-shadow:0 0 3px rgba(0,0,0,.55),0 2px 14px rgba(0,0,0,.75),0 0 46px rgba(0,0,0,.55)"
        for i, p in enumerate(items):
            pg.set_content(f'''<!doctype html><meta charset=utf-8><style>{design.CSS}</style><body style="background:transparent;color:#FBF6EA;{sd}">
<div style="position:absolute;left:80px;right:80px;top:250px;height:660px;display:flex;align-items:center"><div class="fit" data-height="660" data-start="1.25" style="width:100%">
<p class="a" style="font-size:calc(80px*var(--k));line-height:2.05">{design.arabic(p, "#EBCB93")}</p>
<p class="u" style="margin-top:14px;font-size:calc(40px*var(--k));line-height:2.15">{esc(p["ur"])}</p>
<p class="e" style="margin-top:20px;font-size:calc(44px*var(--k));line-height:1.28">{esc(p["en"].rstrip("."))}</p>
<p class="e" style="margin-top:22px;font-size:30px;color:#EBCB93">{html.escape(p["label"])}</p></div></div></body>''')
            pg.evaluate("document.fonts.ready.then(()=>1)")
            pg.wait_for_timeout(250)
            if pg.evaluate(design.FIT) < .62:
                raise SystemExit(f"{p['label']} is too long to read on a reel; choose shorter ayahs")
            pg.screenshot(path=f"{folder}/s{i}.png", omit_background=True)
        b.close()


def main():
    a = argparse.ArgumentParser()
    for x in ("--video", "--ref", "--out"):
        a.add_argument(x, required=True)
    a.add_argument("--audio"), a.add_argument("--reciter", choices=RECITERS)
    a.add_argument("--forward", default=""), a.add_argument("--text", default="")
    a = a.parse_args()
    if bool(a.audio) == bool(a.reciter):
        raise SystemExit("give --reciter or --audio (one of them)")
    if not Path(a.video).exists():
        raise SystemExit(f"{a.video} not found")
    m = re.fullmatch(r"(\d+):(\d+)(?:-(\d+))?", a.ref.strip())
    if not m:
        raise SystemExit("write the ayahs like 94:1-8 or 2:152")
    s, lo, hi = int(m[1]), int(m[2]), int(m[3] or m[2])
    bism = lo == 1 and s not in (1, 9)
    refs = (["1:1"] if bism else []) + [f"{s}:{n}" for n in range(lo, hi + 1)]
    items = []
    for x in refs:
        p = verify.ayah({"ref": x})
        design.glyph_check(p)
        items.append(p)
    surah = verify.quran()["names"][s][1]
    if bism:
        items[0]["ar"] = [(items[0]["ar"][0][0], None)]
        items[0]["label"] = f"Surah {surah}"
    if a.reciter:
        items[0]["label"] += f" · {RECITERS[a.reciter][0]}"

    work, clear = tempfile.TemporaryDirectory(), True
    if a.reciter:
        a.audio, times = recite(a.reciter, refs, work.name)
    else:
        times, clear = timings(a.audio, len(items))
    end = length(a.audio) + 1.2
    keep = {int(x) - 1 for x in a.forward.split(",") if x}
    sh_ = shots(a.video)
    need, seq, back = round(end * FPS), [], False
    while need > 0:
        for i in (reversed(range(len(sh_))) if back else range(len(sh_))):
            n = min(sh_[i][1] - sh_[i][0], need)
            if n > 0:
                seq.append((i, back and i not in keep, n))
                need -= n
        back = not back

    with tempfile.TemporaryDirectory() as t:
        subtitle(items, t)
        g = np.zeros((1920, 1080, 4), np.uint8)
        y = np.arange(1920)
        g[..., 3] = (np.clip(np.interp(y, [0, 300, 850, 1150], [70, 105, 80, 0]), 0, 255)).astype(np.uint8)[:, None]
        cv2.imwrite(f"{t}/shade.png", g)
        # frame by frame: pick source frames in playing order (kept as JPEG to save memory)
        c, frames = cv2.VideoCapture(str(a.video)), []
        while True:
            ok, fr = c.read()
            if not ok:
                break
            k = max(1080 / fr.shape[1], 1920 / fr.shape[0])
            fr = cv2.resize(fr, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4) if k != 1 else fr
            y0, x0 = (fr.shape[0] - 1920) // 2, (fr.shape[1] - 1080) // 2
            frames.append(cv2.imencode(".jpg", fr[y0:y0 + 1920, x0:x0 + 1080], [cv2.IMWRITE_JPEG_QUALITY, 97])[1].tobytes())
        order = []
        for i, rev, n in seq:
            x, z = sh_[i]
            order += (list(range(z - 1, x - 1, -1)) if rev else list(range(x, z)))[:n]
        with open(f"{t}/base.mjpg", "wb") as w:
            for o in order:
                w.write(frames[o])
        del frames
        f = ["[0:v]scale=1080:1920:in_range=full:out_range=tv,setsar=1[v0]"]
        f.append("[v0][2:v]overlay=0:0[w0]")
        for k, (b, e) in enumerate(times):
            on = max(0.15, b - .12)
            off = times[k + 1][0] - .16 if k + 1 < len(times) else end - .45
            f.append(f"[{k+3}:v]format=rgba,fade=in:st={on:.2f}:d=0.28:alpha=1,fade=out:st={off-.28:.2f}:d=0.28:alpha=1[t{k}]")
            f.append(f"[w{k}][t{k}]overlay=0:0:enable='between(t,{on:.2f},{off:.2f})'[w{k+1}]")
        f.append(f"[w{len(times)}]fade=out:st={end-.5:.2f}:d=0.5,format=yuv420p[v]")
        f.append(f"[1:a]highpass=f=70,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000,apad=whole_dur={end:.2f},afade=out:st={end-1:.2f}:d=1,aformat=channel_layouts=stereo[a]")
        imgs = sum([["-loop", "1", "-framerate", FPS, "-t", f"{end:.2f}", "-i", f"{t}/s{k}.png"] for k in range(len(items))], [])
        sh("ffmpeg", "-y", "-f", "mjpeg", "-framerate", FPS, "-i", f"{t}/base.mjpg", "-i", a.audio, "-loop", "1", "-framerate", FPS, "-t", f"{end:.2f}", "-i", f"{t}/shade.png", *imgs,
           "-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]", "-t", f"{end:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", a.out)
    label = f"{surah} {s}:{lo}" + (f"-{hi}" if hi > lo else "")
    credit = f"\n🎙️ {RECITERS[a.reciter][0]}, audio from Quran Foundation (Quran.com)" if a.reciter else ""
    cap = (a.text.strip() or "Listen to the end, and save this for when you need it.") + f"\n\nQuran recitation of Surah {surah} with Urdu and English translation.\n\n📖 {label}{credit}\n\n#quran #quranrecitation #tilawat #islamicreminders #muslim\n"
    Path(a.out).with_suffix(".txt").write_text(cap, encoding="utf-8")
    work.cleanup()
    for x, (b, e) in zip(refs, times):
        print(f"{x:7} {b:6.2f} - {e:6.2f}")
    print("shots:", [(i + 1, "reverse" if r else "forward", n) for i, r, n in seq], "" if clear else "\nCHECK THE TIMING: pauses were not clear")


if __name__ == "__main__":
    main()
