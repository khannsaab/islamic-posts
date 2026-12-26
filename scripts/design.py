"""Turns checked text into HTML, then a picture. Three looks: book, worn, red."""
import base64, html, os
from pathlib import Path
from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

A = Path(__file__).resolve().parent.parent / "assets"
W, H = 1080, 1350
DIG = "٠١٢٣٤٥٦٧٨٩"
mark = lambda n: "۝" + "".join(DIG[int(c)] for c in str(n))
uri = lambda f, t: f"data:{t};base64," + base64.b64encode((A / f).read_bytes()).decode()

FONTS = {"AQ": "arabic.woff2", "NU": "urdu.woff2", "EB": "latin-400-normal.woff2"}
CSS = "".join(f"@font-face{{font-family:{n};src:url({uri('fonts/' + f, 'font/woff2')})}}" for n, f in FONTS.items())
CSS += f"@font-face{{font-family:EB;font-style:italic;src:url({uri('fonts/latin-400-italic.woff2', 'font/woff2')})}}"
CSS += f"@font-face{{font-family:EB;font-weight:500;src:url({uri('fonts/latin-500-normal.woff2', 'font/woff2')})}}"
CSS += "*{margin:0;box-sizing:border-box}p{text-align:center;text-wrap:balance}.a{font-family:AQ;direction:rtl}.u{font-family:NU,EB;direction:rtl}.e{font-family:EB}.g{font-family:AQ;font-style:normal;font-weight:400;line-height:1}"


def glyph_check(p):
    """Refuse text that a font cannot draw (it would show as an empty box)."""
    for font, text in (("AQ", " ".join(t for t, _ in p["ar"]).translate(TANWEEN) + p["surah_ar"]), ("NU", p["ur"].replace("ﷺ", "")),
                       ("EB", (p["en"] + p["label"] + p.get("title", "")).replace("ﷺ", ""))):
        cmap = TTFont(A / "fonts" / FONTS[font]).getBestCmap()
        if font == "NU":                     # brackets and ! come from the Latin font
            cmap = {**cmap, **TTFont(A / "fonts" / FONTS["EB"]).getBestCmap()}
        miss = {c for c in text if not c.isspace() and ord(c) not in cmap}
        if miss:
            raise ValueError(f"font {font} cannot draw: " + " ".join(f"{c} U+{ord(c):04X}" for c in miss))


# The dataset writes "open" tanween with three codes that this font draws as other marks.
# These are the proper Unicode codes for the same marks.
TANWEEN = str.maketrans({"\u0657": "\u08f0", "\u065e": "\u08f1", "\u0656": "\u08f2"})


def arabic(p, color="inherit"):
    return " ".join(html.escape(t.translate(TANWEEN)) + (f' <span style="font-size:.84em;color:{color}">{mark(n)}</span>' if n else "") for t, n in p["ar"])


def sal(t):
    return html.escape(t, quote=False).replace("ﷺ", '<span class="g">ﷺ</span>')


def ornament():
    def star(x, y, r):
        a = r * .707
        box = f'<rect x="{-a}" y="{-a}" width="{2*a}" height="{2*a}"'
        return f'<g transform="translate({x} {y})">{box}/>{box} transform="rotate(45)"/></g><circle cx="{x}" cy="{y}" r="4.5" fill="#0b0805"/>'
    side = lambda x0: "".join(star(x0 + 18 + i * 34, 18 + j * 34, 17) for i in range(5) for j in range(3))
    return f'''<svg width="800" height="104" viewBox="0 0 800 104" style="display:block"><defs>
<clipPath id="l"><path d="M9 9H200C176 24 164 38 150 52C164 66 176 80 200 95H9Z"/></clipPath>
<clipPath id="r"><path d="M791 9H600C624 24 636 38 650 52C636 66 624 80 600 95H791Z"/></clipPath></defs>
<g fill="none" stroke="#0b0805"><rect x="2" y="2" width="796" height="100" stroke-width="4"/><rect x="9" y="9" width="782" height="86" stroke-width="1.5"/>
<g clip-path="url(#l)" stroke-width="2">{side(4)}</g><g clip-path="url(#r)" stroke-width="2">{side(624)}</g>
<path d="M200 9C176 24 164 38 150 52C164 66 176 80 200 95M600 9C624 24 636 38 650 52C636 66 624 80 600 95" stroke-width="3.5"/>
<path d="M212 13C190 27 176 40 163 52C176 64 190 77 212 91H588C610 77 624 64 637 52C624 40 610 27 588 13Z" stroke-width="1.5"/></g></svg>'''


# --k shrinks long text until it fits its box (data-max = lowest allowed bottom edge in px)
def book_page(p):
    return f'''<body style="width:1050px;height:1462px;background:#fff;color:#0d0906"><div style="position:absolute;left:110px;top:112px;width:800px">
<div style="position:relative">{ornament()}<p class="a" style="position:absolute;inset:0;font-size:44px;line-height:98px">{p["surah_ar"]}</p></div>
<div class="fit" data-max="1262" data-aim="1120" data-start="1.44">
<p class="a" style="margin:22px 8px 0;font-size:calc(61px*var(--k));line-height:2.42">{arabic(p)}</p>
<p class="u" style="margin:26px 20px 0;font-size:calc(34px*var(--k));line-height:2.2">{sal(p["ur"])}</p>
<p class="e" style="margin:26px 20px 0;font-size:calc(37px*var(--k));line-height:1.34">{sal(p["en"])}</p>
<p class="e" style="margin-top:20px;font-size:30px;line-height:1.3">{html.escape(p["label"])}</p></div></div></body>'''


def _handle(name):
    return f'<p class="e" style="position:absolute;left:0;right:0;bottom:42px;font-size:28px;color:#E3CDBB">{html.escape(name)}</p>' if name else ""


def _bg(inner):
    return f'<body style="width:{W}px;height:{H}px;background:#5C161A url({uri("leather.jpg", "image/jpeg")});color:#F6EBDD">{inner}</body>'


def worn(p, handle):
    return _bg(f'''<div style="position:absolute;left:40px;top:60px;width:1000px;height:680px;display:flex;align-items:center;justify-content:center;color:#2A211A;background:url({uri("worn-page.png", "image/png")}) 0 0/100% 100%">
<p class="a fit" data-height="525" data-start="1.4" style="width:760px;font-size:calc(66px*var(--k));line-height:2.5">{arabic(p, "#7A1F22")}</p></div>
<div class="fit" data-max="{1262 if handle else 1290}" style="position:absolute;left:110px;right:110px;top:775px">
<p class="u" style="font-size:calc(34px*var(--k));line-height:2.25">{sal(p["ur"])}</p>
<p class="e" style="margin-top:22px;font-style:italic;font-size:calc(40px*var(--k));line-height:1.28">{sal(p["en"])}</p>
<p class="e" style="margin-top:24px;font-size:33px;line-height:1.3">{html.escape(p["label"])}</p></div>{_handle(handle)}''')


def red(p, handle):
    return _bg(f'''<div style="position:absolute;inset:0 110px;display:flex;align-items:center"><div class="fit" data-height="1060" style="width:100%">
<p class="e" style="font-weight:500;font-size:48px;line-height:1.3">{sal(p["title"])}</p>
<p class="a" style="margin-top:34px;font-size:calc(66px*var(--k));line-height:2.35">{arabic(p, "#E9C48A")}</p>
<p class="u" style="margin-top:30px;font-size:calc(38px*var(--k));line-height:2.25">{sal(p["ur"])}</p>
<p class="e" style="margin-top:30px;font-size:calc(44px*var(--k));line-height:1.32">{sal(p["en"])}</p>
<p class="e" style="margin-top:34px;font-size:33px;line-height:1.3">{html.escape(p["label"])}</p></div></div>{_handle(handle)}''')


FIT = '''() => { const bad=[]; for (const e of document.querySelectorAll('.fit')) { let k=+(e.dataset.start||1.12);
 const over=()=>{const r=e.getBoundingClientRect(); return e.dataset.height? r.height>+e.dataset.height : r.bottom>+(k>1&&e.dataset.aim||e.dataset.max)};
 e.style.setProperty('--k',k); while(over()&&k>.5){k-=.02;e.style.setProperty('--k',k)} bad.push(k)} return Math.min(...bad) }'''


def shoot(body, out, size, scale=1):
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME") or None, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=scale)
        pg.set_content(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}")
        pg.evaluate("document.fonts.ready.then(()=>1)")
        pg.wait_for_timeout(400)
        k = pg.evaluate(FIT)
        pg.screenshot(path=str(out))
        b.close()
    if k < .70:
        raise ValueError(f"text is too long for this design (would shrink to {k:.0%}); use an excerpt or another style")
    return k


def card(p, style, out, handle=""):
    return shoot({"worn": worn, "red": red}[style](p, handle), out, (W, H))


def page_texture(p, out):
    return shoot(book_page(p), out, (1050, 1462), 3)
