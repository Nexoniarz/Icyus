"""The Icyus documentation site, written into site/ by tools/build.py.

Every page uses Icyus itself (site/assets/ holds a copy of dist/), so the site is also the test
that the components work. The bar at the top changes the accent, light/dark, contrast, motion and
size live; the choice is kept in the browser (localStorage) between pages.
"""
import html
import json
import shutil

PAGES = [
    ("index.html", "Start", "home"),
    ("color.html", "Colour", "palette"),
    ("type.html", "Type", "type"),
    ("shape-motion.html", "Shape and motion", "motion"),
    ("components.html", "Components", "grid"),
    ("tokens.html", "Tokens", "code"),
    ("versions.html", "Versions", "history"),
]

# Accents to try with one click. Any colour works; these just show the range.
ACCENTS = [("Polar blue", "#3b63b0"), ("Teal", "#00796b"), ("Moss", "#4e7a2a"), ("Ochre", "#9a6b00"),
           ("Coral", "#c2452d"), ("Rose", "#b2386b"), ("Violet", "#6d4fc2"), ("Slate", "#56606e")]

ICONS = {  # small line icons, 24px grid
    "home": '<path d="M4 11 12 4l8 7v9h-5v-6H9v6H4z"/>',
    "palette": '<circle cx="12" cy="12" r="8"/><circle cx="9" cy="9.5" r="1.3"/><circle cx="14.5" cy="8.5" r="1.3"/><circle cx="16" cy="13" r="1.3"/>',
    "type": '<path d="M5 6h14M12 6v13M9 19h6"/>',
    "motion": '<path d="M4 16c4 0 4-8 8-8s4 8 8 8"/>',
    "grid": '<rect x="4" y="4" width="7" height="7" rx="2"/><rect x="13" y="4" width="7" height="7" rx="2"/><rect x="4" y="13" width="7" height="7" rx="2"/><rect x="13" y="13" width="7" height="7" rx="2"/>',
    "code": '<path d="m9 7-5 5 5 5M15 7l5 5-5 5"/>',
    "history": '<path d="M4 12a8 8 0 1 0 3-6.2M4 4v4h4M12 8v4l3 2"/>',
}


def icon(name):
    return ('<svg class="site-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % ICONS[name])


e = html.escape

# Runs before the page is drawn, so a saved choice never flashes the default first.
EARLY = """<script>
(() => {
  try {
    const s = JSON.parse(localStorage.getItem("icyus-site") || "{}"), r = document.documentElement;
    if (s.seed) r.style.setProperty("--ic-seed", s.seed);
    if (s.turn) r.style.setProperty("--ic-turn", s.turn);
    for (const k of ["theme", "contrast", "motion", "density", "black"]) if (s[k]) r.dataset[k] = s[k];
  } catch (e) {}
})();
</script>"""

CONTROLS = """<script>
(() => {
  const r = document.documentElement, key = "icyus-site";
  // any CSS colour as #rrggbb (what a colour input needs), drawn once on a tiny canvas
  const paint = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const toHex = window.siteToHex = (css) => {
    paint.clearRect(0, 0, 1, 1); paint.fillStyle = "#000"; paint.fillStyle = css; paint.fillRect(0, 0, 1, 1);
    const [R, G, B] = paint.getImageData(0, 0, 1, 1).data;
    return "#" + [R, G, B].map((v) => v.toString(16).padStart(2, "0")).join("");
  };
  const load = () => { try { return JSON.parse(localStorage.getItem(key) || "{}"); } catch (e) { return {}; } };
  const save = (k, v) => { const s = load(); if (v) s[k] = v; else delete s[k]; localStorage.setItem(key, JSON.stringify(s)); };
  const show = () => {
    const s = load();
    document.querySelectorAll("[data-set]").forEach((b) => {
      const [k, v] = b.dataset.set.split(":");
      b.setAttribute("aria-pressed", String((s[k] || "") === v));
    });
    document.querySelectorAll("[data-seed]").forEach((b) => b.setAttribute("aria-pressed", String((s.seed || "") === b.dataset.seed)));
    const pick = document.getElementById("site-seed");
    if (pick) pick.value = toHex(s.seed || "#3b63b0");
  };
  // the colour playground (Colour page) and this panel keep each other up to date
  const changed = () => document.dispatchEvent(new Event("site-look"));
  document.addEventListener("site-look-set", show);
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-set], [data-seed]");
    if (!b) return;
    if (b.dataset.seed !== undefined) {
      const v = b.dataset.seed;
      if (v) r.style.setProperty("--ic-seed", v); else r.style.removeProperty("--ic-seed");
      save("seed", v);
      changed();
    } else {
      const [k, v] = b.dataset.set.split(":");
      if (v) r.dataset[k] = v; else delete r.dataset[k];
      save(k, v);
    }
    show();
  });
  document.addEventListener("input", (ev) => {
    if (ev.target.id !== "site-seed") return;
    r.style.setProperty("--ic-seed", ev.target.value);
    save("seed", ev.target.value);
    document.querySelectorAll("[data-seed]").forEach((b) => b.setAttribute("aria-pressed", "false"));
    changed();
  });
  show();
})();
</script>"""


def seg(name, options):
    """A row of buttons (a connected button group) that set one setting."""
    out = ['<div class="ic-button-group" role="group" aria-label="%s">' % e(name)]
    for label, value in options:
        out.append('<button class="ic-button ic-button--sm" type="button" data-set="%s">%s</button>' % (e(value), e(label)))
    out.append("</div>")
    return "".join(out)


def settings_panel():
    swatches = "".join('<button class="site-accent" type="button" data-seed="%s" style="--c:%s" title="%s"><span class="ic-visually-hidden">%s</span></button>'
                       % (c, c, e(n), e(n)) for n, c in ACCENTS)
    return """
<button class="ic-button ic-button--tonal ic-button--sm ic-menu-trigger site-settings-button" type="button" popovertarget="site-settings" style="--ic-anchor: --site-look">Look</button>
<div id="site-settings" class="ic-menu site-settings" popover style="--ic-anchor: --site-look">
  <p class="ic-label-sm">Accent colour</p>
  <div class="site-accents">
    <button class="site-accent site-accent--default" type="button" data-seed="" title="Default"><span class="ic-visually-hidden">Default</span></button>
    %s
    <label class="site-accent site-accent--any" title="Any colour"><input id="site-seed" type="color" aria-label="Any colour"></label>
  </div>
  <p class="ic-label-sm">Appearance</p>
  %s
  <p class="ic-label-sm">Dark background</p>
  %s
  <p class="ic-label-sm">Contrast</p>
  %s
  <p class="ic-label-sm">Motion</p>
  %s
  <p class="ic-label-sm">Size</p>
  %s
</div>""" % (swatches,
             seg("Appearance", [("System", "theme:"), ("Light", "theme:light"), ("Dark", "theme:dark")]),
             seg("Dark background", [("Grey", "black:"), ("OLED black", "black:on")]),
             seg("Contrast", [("System", "contrast:"), ("Standard", "contrast:standard"), ("High", "contrast:high")]),
             seg("Motion", [("Springy", "motion:"), ("Plain", "motion:productive")]),
             seg("Size", [("Comfortable", "density:"), ("Compact", "density:compact")]))


def page(name, title, body, version, prefix=""):
    nav = []
    for file, label, ic in PAGES:
        current = ' aria-current="page"' if file == name else ""
        nav.append('<li><a class="ic-nav__item" href="%s%s"%s>%s%s</a></li>' % (prefix, file, current, icon(ic), e(label)))
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s · Icyus</title>
%s
<link rel="stylesheet" href="%sassets/icyus.css">
<link rel="stylesheet" href="%sassets/site.css">
<script src="%sassets/icyus.js" defer></script>
<script src="%sassets/motion.js" defer></script>
</head>
<body>
<div class="site">
  <nav class="ic-nav ic-nav--vertical site-nav" aria-label="Pages">
    <a class="ic-nav__brand site-brand" href="%sindex.html"><span class="site-mark" aria-hidden="true"></span>Icyus</a>
    <ul class="ic-nav__list">%s</ul>
    <span class="ic-nav__spacer"></span>
    <p class="site-version">Version %s</p>
  </nav>
  <main class="site-main">
    <header class="site-top">%s</header>
    %s
  </main>
</div>
%s
</body>
</html>
""" % (e(title), EARLY, prefix, prefix, prefix, prefix, prefix, "".join(nav), e(version), settings_panel(), body, CONTROLS)


# ---- pages ----------------------------------------------------------------------------------

def index_page(version):
    return """
<section class="ic-hero site-hero">
  <p class="ic-label-sm">Design system · %s</p>
  <h1 class="ic-display-lg">Icyus</h1>
  <p class="ic-body-lg site-lede">A design system that looks and moves like Material 3 Expressive, but is its own
  thing: round shapes, springy motion and colour made from one accent. Pick any accent and every colour follows. Press <b>Look</b> at the top to try it.</p>
  <div class="ic-cluster">
    <a class="ic-button ic-button--primary" href="components.html">See the components</a>
    <a class="ic-button" href="tokens.html">Browse the tokens</a>
  </div>
</section>

<section class="site-section">
  <h2>What makes it Icyus</h2>
  <div class="site-grid" data-ic-arrive>
    <article class="ic-card"><div class="ic-card__header"><h3 class="ic-card__title">One colour in, everything out</h3></div>
      <div class="ic-card__body"><p>You choose an accent. Icyus makes every other colour from it: backgrounds, text, borders,
      a calmer version for quiet highlights, and the opposite colour for the focus ring. Red and green stay the same,
      so errors always look like errors. The build checks that text stays readable with all kinds of accents.</p></div></article>
    <article class="ic-card"><div class="ic-card__header"><h3 class="ic-card__title">Chosen things lean forward</h3></div>
      <div class="ic-card__body"><p>Corners are round, as in Material 3 Expressive. When something is chosen (a menu item,
      a card, a tab) its top corner on the reading side gets sharper, so it looks like it points the way you read.
      Pressing anything makes all its corners a bit sharper for a moment.</p></div></article>
    <article class="ic-card"><div class="ic-card__header"><h3 class="ic-card__title">Springs, not slides</h3></div>
      <div class="ic-card__body"><p>Things grow into place with a small spring instead of sliding in from the side.
      A press ripples out from your finger. Indicators grow from where you start reading. If you'd rather have plain
      motion, or your system asks for less, Icyus switches to short, simple fades.</p></div></article>
    <article class="ic-card"><div class="ic-card__header"><h3 class="ic-card__title">Wide headings, calm text</h3></div>
      <div class="ic-card__body"><p>Icyus uses Mona Sans, a font that can get wider. Big headings are set wide and bold
      so they stand out; normal text keeps the regular width so it's easy to read.</p></div></article>
    <article class="ic-card"><div class="ic-card__header"><h3 class="ic-card__title">Flat, with clear edges</h3></div>
      <div class="ic-card__body"><p>No glass, no fake 3D. Boxes are told apart by colour and a thin edge. Only things that
      float above the page (menus, dialogs) get a shadow.</p></div></article>
    <article class="ic-card"><div class="ic-card__header"><h3 class="ic-card__title">Tokens first</h3></div>
      <div class="ic-card__body"><p>Every colour, size, corner and spring is a token in the standard design token format
      (DTCG). The same tokens become CSS, JSON for other tools, and Lua for apps that draw their own windows.</p></div></article>
  </div>
</section>

<section class="site-section">
  <h2>Using it</h2>
  <p>Add the stylesheet and, if you want menus, pickers and tabs to work, the two scripts. The fonts folder goes next to the CSS.</p>
  <pre class="site-code"><code>&lt;link rel="stylesheet" href="icyus.css"&gt;
&lt;script src="icyus.js" defer&gt;&lt;/script&gt;
&lt;script src="motion.js" defer&gt;&lt;/script&gt;</code></pre>
  <p>To use your own accent, set one variable on the page:</p>
  <pre class="site-code"><code>:root { --ic-seed: #00796b; }</code></pre>
  <p>Dark mode, high contrast and plain motion follow the system on their own. To force one, set
  <code>data-theme="dark"</code>, <code>data-contrast="high"</code> or <code>data-motion="productive"</code> on <code>&lt;html&gt;</code>.
  For true black in dark mode (nice on OLED screens), add <code>data-black</code>.
  For smaller controls, add <code>data-density="compact"</code> to any element.</p>
</section>
""" % e(version)


def color_page(tokens, everything):
    roles = [p[11:] for p in everything if p.startswith("color.role.")]
    groups = [("Backgrounds", ["surface", "surface-dim", "surface-bright", "surface-container-lowest", "surface-container-low",
                               "surface-container", "surface-container-high", "surface-container-highest"], "on-surface"),
              ("Accent", ["primary", "primary-container", "secondary", "secondary-container"], None),
              ("Opposite colour and 'you are here'", ["tertiary", "tertiary-container", "signal"], None),
              ("Meaning", ["error", "error-container", "success", "success-container"], None),
              ("Text and lines", ["on-surface", "on-surface-variant", "outline", "outline-variant", "rim"], None),
              ("Other", ["inverse-surface", "inverse-primary", "scrim"], None)]
    out = ["""
<h1>Colour</h1>
<p class="site-lede">Icyus has one starting colour, the accent. Everything else is made from it, so you never set
a list of colours by hand. Change the accent with <b>Look</b> at the top and watch this page follow.</p>

<section class="site-section site-play" aria-labelledby="play-title">
  <h2 id="play-title">Play with colour</h2>
  <p>Turn the wheel and see the whole system change. Your colour is saved in this browser and the rest of the
  site uses it too, until you press <b>Reset</b>.</p>
  <div class="site-play-grid">
    <div class="ic-card site-play-controls"><div class="ic-card__body ic-stack">
      <label class="ic-field"><span class="ic-field__label">Hue: where on the colour wheel</span>
        <input class="ic-slider site-hue" id="play-hue" type="range" min="0" max="359" step="1"></label>
      <label class="ic-field"><span class="ic-field__label">Colourfulness: from grey to vivid</span>
        <input class="ic-slider" id="play-chroma" type="range" min="0" max="0.3" step="0.005"></label>
      <label class="ic-field"><span class="ic-field__label">Second colour: how far round the wheel</span>
        <input class="ic-slider" id="play-turn" type="range" min="0" max="359" step="1"></label>
      <div class="ic-cluster">
        <label class="site-accent site-accent--any site-play-pick" title="Pick an exact colour"><input id="play-pick" type="color" aria-label="Pick an exact colour"></label>
        <button class="ic-button ic-button--tonal ic-button--sm" type="button" id="play-random">Surprise me</button>
        <button class="ic-button ic-button--ghost ic-button--sm" type="button" id="play-reset">Reset</button>
      </div>
      <pre class="site-code site-play-code"><code id="play-code"></code></pre>
      <button class="ic-button ic-button--sm" type="button" id="play-copy">Copy CSS</button>
    </div></div>
    <div class="ic-card site-play-preview" aria-label="Preview"><div class="ic-card__body ic-stack">
      <p class="ic-label-sm" style="color:var(--ic-color-primary)">Preview</p>
      <h3 class="ic-headline-sm">Good morning</h3>
      <p class="ic-text-secondary">Three new photos are waiting, and your backup finished an hour ago.</p>
      <div class="ic-cluster">
        <button class="ic-button ic-button--primary" type="button">Open photos</button>
        <button class="ic-button ic-button--tonal" type="button">Later</button>
      </div>
      <div class="ic-cluster">
        <button class="ic-chip" type="button" aria-pressed="true">Favourites</button>
        <button class="ic-chip" type="button" aria-pressed="false">Albums</button>
        <label class="ic-choice"><input class="ic-switch" type="checkbox" checked> Back up</label>
      </div>
      <progress class="ic-progress" value="70" max="100">70%</progress>
      <div class="ic-cluster">
        <span class="site-play-focus">Focus ring</span>
        <span class="ic-badge ic-badge--accent">New</span>
        <span class="site-play-chip" style="background:var(--ic-color-tertiary-container);color:var(--ic-color-on-tertiary-container)">Second colour</span>
      </div>
    </div></div>
  </div>
</section>
<script>
document.addEventListener("DOMContentLoaded", () => { // after the Look panel's script, which it shares helpers with
  const r = document.documentElement, key = "icyus-site";
  const $ = (id) => document.getElementById(id);
  const load = () => { try { return JSON.parse(localStorage.getItem(key) || "{}"); } catch (e) { return {}; } };
  const store = (s) => localStorage.setItem(key, JSON.stringify(s));
  const DEFAULT = { h: 259, c: 0.135, turn: 165 };
  // a colour (any CSS) to hue and colourfulness, by sRGB -> OKLab -> OKLCH
  const toLch = (hex) => {
    const n = parseInt(hex.slice(1), 16), lin = (v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    const R = lin(n >> 16 & 255), G = lin(n >> 8 & 255), B = lin(n & 255);
    const l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B);
    const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
    const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
    const a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, b = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
    return { c: Math.hypot(a, b), h: (Math.atan2(b, a) * 180 / Math.PI + 360) % 360 };
  };
  const current = () => {
    const s = load(); let h = DEFAULT.h, c = DEFAULT.c;
    const m = /^oklch\\(0\\.55 ([\\d.]+) ([\\d.]+)\\)$/.exec(s.seed || "");
    if (m) { c = +m[1]; h = +m[2]; } else if (s.seed) ({ h, c } = toLch(window.siteToHex(s.seed)));
    return { h, c, turn: s.turn ? +s.turn : DEFAULT.turn, custom: !!s.seed || !!s.turn };
  };
  const show = () => {
    const v = current();
    $("play-hue").value = Math.round(v.h); $("play-chroma").value = v.c; $("play-turn").value = Math.round(v.turn);
    ["play-hue", "play-chroma", "play-turn"].forEach((id) => $(id).dispatchEvent(new Event("input-sync")));
    $("play-pick").value = window.siteToHex(getComputedStyle(r).getPropertyValue("--ic-seed").trim() || "#3b63b0");
    $("play-code").textContent = ":root {\\n  --ic-seed: " + (load().seed || "#3b63b0 /* the default */") + ";" +
      (v.turn !== DEFAULT.turn ? "\\n  --ic-turn: " + Math.round(v.turn) + ";" : "") + "\\n}";
    // the sliders' own fill, which icyus.js keeps in step when you drag
    for (const id of ["play-hue", "play-chroma", "play-turn"]) {
      const el = $(id), f = (el.value - el.min) / (el.max - el.min);
      el.style.setProperty("--ic-slider-pos", "calc(" + (f * 100).toFixed(2) + "% + " + (0.5 - f).toFixed(3) + " * var(--_thumb))");
    }
  };
  const set = (seed, turn) => {
    const s = load();
    if (seed === undefined) {} else if (seed) { s.seed = seed; r.style.setProperty("--ic-seed", seed); } else { delete s.seed; r.style.removeProperty("--ic-seed"); }
    if (turn === undefined) {} else if (turn !== null && turn !== DEFAULT.turn) { s.turn = String(turn); r.style.setProperty("--ic-turn", turn); } else { delete s.turn; r.style.removeProperty("--ic-turn"); }
    store(s); show(); document.dispatchEvent(new Event("site-look-set"));
  };
  const fromSliders = () => set("oklch(0.55 " + (+$("play-chroma").value).toFixed(3) + " " + $("play-hue").value + ")");
  $("play-hue").addEventListener("input", fromSliders);
  $("play-chroma").addEventListener("input", fromSliders);
  $("play-turn").addEventListener("input", () => set(undefined, +$("play-turn").value));
  $("play-pick").addEventListener("input", (e) => set(e.target.value));
  $("play-random").addEventListener("click", () => set("oklch(0.55 " + (0.06 + Math.random() * 0.16).toFixed(3) + " " + Math.floor(Math.random() * 360) + ")"));
  $("play-reset").addEventListener("click", () => set("", null));
  $("play-copy").addEventListener("click", async (e) => {
    try { await navigator.clipboard.writeText($("play-code").textContent); e.target.textContent = "Copied"; }
    catch (err) { e.target.textContent = "Select the text and copy it"; }
    setTimeout(() => (e.target.textContent = "Copy CSS"), 1600);
  });
  document.addEventListener("site-look", show);
  show();
});
</script>

<section class="site-section">
<h2>Roles</h2>
<p>A role says what a colour is <em>for</em>, not what it looks like. Use roles in your work (for example
<code>var(--ic-color-primary)</code>), and dark mode, high contrast and any accent will just work.
Every background role has an "on" role for text and icons on top of it.</p>"""]
    for title, names, fg in groups:
        out.append('<h3 class="site-sub">%s</h3><div class="site-swatches">' % e(title))
        for n in names:
            if n not in roles:
                continue
            on = fg or ("on-" + n if "on-" + n in roles else ("inverse-on-surface" if n == "inverse-surface" else None))
            desc = everything["color.role." + n]["description"]
            text_color = "var(--ic-color-%s)" % on if on else ("var(--ic-color-surface)" if n.startswith(("on-", "outline")) else "var(--ic-color-on-surface)")
            out.append('<div class="site-swatch"><div class="swatch-chip" style="background:var(--ic-color-%s);color:%s">Aa</div>'
                       '<div><code>--ic-color-%s</code><p>%s</p></div></div>' % (n, text_color, n, e(desc)))
        out.append("</div>")
    out.append("</section>")

    palettes = sorted({p.split(".")[2] for p in tokens if p.startswith("color.palette.")},
                      key=lambda n: ["primary", "secondary", "tertiary", "neutral", "neutral-variant", "error", "success"].index(n))
    tones = sorted({int(p.split(".")[3]) for p in tokens if p.startswith("color.palette.primary.")})
    out.append("""<section class="site-section"><h2>Palettes</h2>
<p>Each role points at a tone of a palette: 0 is black, 100 is white, and tone 40 is equally light in every palette.
The browser works the palettes out itself from the accent, which is how one variable can change them all.</p>
<div class="site-palettes">""")
    for n in palettes:
        cells = "".join('<span style="background:var(--ic-palette-%s-%d)" title="%s %d"></span>' % (n, t, n, t) for t in tones)
        out.append('<div class="site-palette"><code>%s</code><div class="site-tones">%s</div></div>' % (n, cells))
    out.append('</div><p class="ic-body-sm ic-text-secondary">Tones: %s.</p></section>' % ", ".join(map(str, tones)))
    return "".join(out)


def type_page(tokens, everything):
    out = ["""
<h1>Type</h1>
<p class="site-lede">Icyus uses <b>Mona Sans</b> for everything and <b>Mona Sans Mono</b> for code. Mona Sans can be made
wider, so big headings are set wide and bold to stand out, while body text keeps the normal width.</p>
<section class="site-section"><div class="site-type">"""]
    for path, t in everything.items():
        if not path.startswith("type."):
            continue
        n = path[5:]
        v = t["value"]
        width = tokens[path].get("extensions", {}).get("dev.icyus.width", 100)
        meta = "%s px · weight %s · width %s%%" % (v["fontSize"]["value"], v["fontWeight"], width)
        sample = {"display": "Icyus melts slowly", "headline": "Polar mornings", "title": "Settings and privacy",
                  "body": "The quick brown fox jumps over the lazy dog, then has a nap.", "label": "Save changes"}[n.split("-")[0]]
        out.append('<div class="site-type-row"><div><code>.ic-%s</code><p class="ic-body-sm ic-text-secondary">%s</p>%s</div>'
                   '<p class="ic-%s">%s</p></div>' % (n, e(meta), ('<p class="ic-body-sm">%s</p>' % e(t["description"])) if t["description"] else "", n, e(sample)))
    out.append("</div></section>")
    return "".join(out)


def shape_motion_page(everything):
    shapes = [(p[6:], t["value"]) for p, t in everything.items() if p.startswith("shape.")]
    out = ["""
<h1>Shape and motion</h1>
<section class="site-section"><h2>Corners</h2>
<p>Corners are round, from a small 4 px to fully round pills. Two are special:</p>
<ul><li><b>Drift</b>: a chosen thing's top corner on the reading side becomes sharp, so it points the way you read.</li>
<li><b>Press</b>: while you press something, all its corners become a bit sharper, then spring back.</li></ul>
<div class="site-shapes">"""]
    for n, v in shapes:
        r = "%g%s" % (v["value"], v["unit"])
        style = "border-radius:var(--ic-shape-lg);border-start-end-radius:var(--ic-shape-drift)" if n == "drift" else "border-radius:%s" % r
        out.append('<div class="site-shape"><span style="%s"></span><code>%s</code><small>%s</small></div>' % (style, n, r))
    out.append("""</div>
<p>Try it: press these and hold.</p>
<div class="ic-cluster">
  <button class="ic-button ic-button--primary" type="button">Press me</button>
  <button class="ic-card ic-card--interactive site-press-card" type="button">A card you can press</button>
  <button class="ic-chip" type="button" aria-pressed="true" data-site-toggle>Chosen chip</button>
  <button class="ic-chip" type="button" aria-pressed="false" data-site-toggle>Not chosen</button>
</div>
</section>

<section class="site-section"><h2>Motion</h2>
<p>Icyus moves like Material 3 Expressive: with springs. A spring overshoots a little and settles, which feels
alive without being slow. There are three:</p>
<div class="site-springs">""")
    for n in ("fast", "default", "slow"):
        t = everything["motion.spring." + n]
        out.append('<div class="ic-card site-spring"><div class="ic-card__body"><h3>%s</h3><p>%s</p>'
                   '<div class="site-track"><span style="transition-duration:var(--ic-spring-%s-duration);transition-timing-function:var(--ic-spring-%s)"></span></div>'
                   '<code>--ic-spring-%s</code></div></div>' % (e(n.capitalize()), e(t["description"]), n, n, n))
    out.append("""</div>
<button class="ic-button" type="button" id="site-spring-go">Play</button>
<h3 class="site-sub">How things move</h3>
<ul>
<li><b>Appearing</b>: things grow from slightly smaller and fade in, with a spring. Lists arrive one item after another.</li>
<li><b>Choosing</b>: the indicator behind a chosen item grows out from its start, then the item's forward corner sharpens.
It doesn't slide over from the old item.</li>
<li><b>Pressing</b>: a ripple spreads from where you pressed, and the corners tighten.</li>
<li><b>Menus</b> open out of the corner next to their button; <b>dialogs</b> grow from the middle.</li>
<li><b>Plain motion</b>: choose <i>Plain</i> under <b>Look</b> (or ask your system for less motion) and the springs become short, simple movements.</li>
</ul>
</section>
<script>
document.getElementById("site-spring-go").addEventListener("click", () => document.querySelector(".site-springs").classList.toggle("go"));
document.querySelectorAll("[data-site-toggle]").forEach((b) => b.addEventListener("click", () => b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"))));
</script>""")
    return "".join(out)


def components_page():
    return """
<h1>Components</h1>
<p class="site-lede">The building blocks. Their class names start with <code>ic-</code>.</p>

<section class="site-section"><h2>Buttons</h2>
<div class="ic-cluster">
  <button class="ic-button ic-button--primary" type="button">Primary</button>
  <button class="ic-button ic-button--tonal" type="button">Tonal</button>
  <button class="ic-button" type="button">Outlined</button>
  <button class="ic-button ic-button--ghost" type="button">Text</button>
  <button class="ic-button ic-button--danger" type="button">Delete</button>
  <button class="ic-button ic-button--primary" type="button" disabled>Disabled</button>
</div>
<div class="ic-cluster">
  <button class="ic-button ic-button--primary ic-button--sm" type="button">Small</button>
  <button class="ic-button ic-button--primary ic-button--lg" type="button">Large</button>
  <div class="ic-button-group" role="group" aria-label="View">
    <button class="ic-button" type="button" aria-pressed="false" data-site-one>Day</button>
    <button class="ic-button" type="button" aria-pressed="true" data-site-one>Week</button>
    <button class="ic-button" type="button" aria-pressed="false" data-site-one>Month</button>
  </div>
</div>
<pre class="site-code"><code>&lt;button class="ic-button ic-button--primary"&gt;Primary&lt;/button&gt;</code></pre>
</section>

<section class="site-section"><h2>Cards</h2>
<div class="site-grid" role="radiogroup" aria-label="Plan">
  <button class="ic-card ic-card--interactive" type="button" role="radio" aria-checked="false" data-site-radio>
    <div class="ic-card__header"><h3 class="ic-card__title">Free</h3><p class="ic-card__subtitle">For trying things out</p></div>
    <div class="ic-card__body">One project, all the basics.</div></button>
  <button class="ic-card ic-card--interactive" type="button" role="radio" aria-checked="true" data-site-radio>
    <div class="ic-card__header"><h3 class="ic-card__title">Team</h3><p class="ic-card__subtitle">Chosen: see the corner</p></div>
    <div class="ic-card__body">Unlimited projects, shared with your team.</div></button>
  <div class="ic-card ic-card--outlined">
    <div class="ic-card__header"><h3 class="ic-card__title">Outlined</h3></div>
    <div class="ic-card__body">A card that is only an edge.</div></div>
</div>
</section>

<section class="site-section"><h2>Text fields</h2>
<div class="site-grid">
  <label class="ic-field"><span class="ic-field__label">Name</span><input class="ic-input" placeholder="Ada Lovelace"><span class="ic-field__hint">As it should appear on the page.</span></label>
  <label class="ic-field"><span class="ic-field__label">Email</span><input class="ic-input" value="not an email" aria-invalid="true"><p class="ic-field__error">That doesn't look like an email address.</p></label>
  <label class="ic-field"><span class="ic-field__label">Search</span><input class="ic-input" type="search" placeholder="Search"></label>
</div>
</section>

<section class="site-section"><h2>Choices</h2>
<div class="ic-stack">
  <label class="ic-choice"><input class="ic-switch" type="checkbox" checked> Wi-Fi</label>
  <label class="ic-choice"><input class="ic-checkbox" type="checkbox" checked> Remember me</label>
  <label class="ic-choice"><input class="ic-checkbox" type="checkbox"> Send me news</label>
  <div class="ic-cluster" role="radiogroup" aria-label="Size">
    <label class="ic-choice"><input class="ic-radio" type="radio" name="size" checked> Small</label>
    <label class="ic-choice"><input class="ic-radio" type="radio" name="size"> Medium</label>
    <label class="ic-choice"><input class="ic-radio" type="radio" name="size"> Large</label>
  </div>
  <label class="ic-field"><span class="ic-field__label">Volume</span><input class="ic-slider" type="range" value="60"></label>
  <div class="ic-cluster">
    <button class="ic-chip" type="button" aria-pressed="true" data-site-toggle>Photos</button>
    <button class="ic-chip" type="button" aria-pressed="false" data-site-toggle>Videos</button>
    <button class="ic-chip" type="button" aria-pressed="false" data-site-toggle>Documents</button>
  </div>
</div>
</section>

<section class="site-section"><h2>Tabs</h2>
<div class="ic-nav-tabs" role="tablist" data-ic-tabs>
  <button class="ic-nav__item" role="tab" aria-selected="true" aria-controls="tab-a" id="t-a">Overview</button>
  <button class="ic-nav__item" role="tab" aria-selected="false" aria-controls="tab-b" id="t-b" tabindex="-1">Activity</button>
  <button class="ic-nav__item" role="tab" aria-selected="false" aria-controls="tab-c" id="t-c" tabindex="-1">Settings</button>
</div>
<div class="ic-tab-panel site-panel" role="tabpanel" id="tab-a" aria-labelledby="t-a">The overview: what's going on at a glance.</div>
<div class="ic-tab-panel site-panel" role="tabpanel" id="tab-b" aria-labelledby="t-b" hidden>Everything that happened lately.</div>
<div class="ic-tab-panel site-panel" role="tabpanel" id="tab-c" aria-labelledby="t-c" hidden>Change how it works.</div>
</section>

<section class="site-section"><h2>Menus and dialogs</h2>
<div class="ic-cluster">
  <button class="ic-button ic-menu-trigger" type="button" popovertarget="site-menu" style="--ic-anchor: --site-menu">Open a menu</button>
  <div id="site-menu" class="ic-menu" popover style="--ic-anchor: --site-menu">
    <p class="ic-menu__label">File</p>
    <button class="ic-menu__item" type="button">New window</button>
    <button class="ic-menu__item" type="button">Open…</button>
    <button class="ic-menu__item" type="button">Save as…</button>
    <hr class="ic-divider">
    <button class="ic-menu__item" type="button">Close</button>
  </div>
  <button class="ic-button ic-button--primary" type="button" data-ic-dialog="site-dialog">Open a dialog</button>
</div>
<dialog class="ic-dialog" id="site-dialog" aria-labelledby="site-dialog-title">
  <div class="ic-dialog__header"><h2 class="ic-dialog__title" id="site-dialog-title">Delete this file?</h2></div>
  <div class="ic-dialog__body"><p class="ic-dialog__description">It goes to the bin, and you can bring it back for 30 days.</p></div>
  <div class="ic-dialog__footer">
    <button class="ic-button ic-button--ghost" type="button" data-ic-close>Keep it</button>
    <button class="ic-button ic-button--danger" type="button" data-ic-close>Delete</button>
  </div>
</dialog>
</section>

<section class="site-section"><h2>Progress and steps</h2>
<div class="ic-stack">
  <progress class="ic-progress" value="64" max="100">64%</progress>
  <progress class="ic-progress">Working…</progress>
  <ol class="ic-steps">
    <li class="ic-steps__item" data-state="done"><span class="ic-steps__marker">1</span></li>
    <li class="ic-steps__item" data-state="done"><span class="ic-steps__marker">2</span></li>
    <li class="ic-steps__item" aria-current="step"><span class="ic-steps__marker">3</span></li>
    <li class="ic-steps__item"><span class="ic-steps__marker">4</span></li>
  </ol>
  <div class="ic-cluster"><span class="ic-badge">Badge</span><span class="ic-badge ic-badge--accent">New</span><span class="ic-badge ic-badge--solid">3</span></div>
</div>
</section>
<section class="site-section"><h2>Messages and hints</h2>
<p>A toast says something happened and goes away by itself. A tooltip explains a button when you point at it or reach it with the keyboard.</p>
<div class="ic-cluster">
  <button class="ic-button ic-button--tonal" type="button" onclick="ic.toast('Changes saved')">Show a toast</button>
  <button class="ic-button" type="button" onclick="ic.toast('File moved to the bin', { action: 'Undo', onAction: () => ic.toast('File restored') })">Toast with Undo</button>
  <span class="ic-tooltip"><button class="ic-button ic-button--ghost" type="button" aria-describedby="site-tip">Point at me</button><span class="ic-tooltip__text" role="tooltip" id="site-tip">A short hint. Escape hides it.</span></span>
</div>
<pre class="site-code"><code>ic.toast("File deleted", { action: "Undo", onAction: restore });</code></pre>
</section>

<section class="site-section"><h2>Date and time</h2>
<p>Use these to pick a day or a time without typing it.</p>
<div class="ic-cluster" style="align-items:flex-start">
  <div class="ic-calendar ic-surface" data-ic-calendar>
    <div class="ic-calendar__header">
      <button class="ic-button ic-button--icon" type="button" data-ic-calendar-step="-1" aria-label="Previous month">‹</button>
      <h3 class="ic-calendar__title" aria-live="polite"></h3>
      <button class="ic-button ic-button--icon" type="button" data-ic-calendar-step="1" aria-label="Next month">›</button>
    </div>
  </div>
  <div class="ic-timepicker ic-surface" data-ic-timepicker data-ic-value="09:30" data-ic-step="5" data-ic-format-toggle></div>
</div>
</section>

<section class="site-section"><h2>Numbers and loading</h2>
<div class="ic-stack">
  <dl class="ic-stat-group">
    <div class="ic-stat"><dt class="ic-stat__label">Photos</dt><dd class="ic-stat__value">1,204</dd><dd class="ic-stat__delta ic-stat__delta--up">12 more this week</dd></div>
    <div class="ic-stat"><dt class="ic-stat__label">Free space</dt><dd class="ic-stat__value">38 GB</dd><dd class="ic-stat__delta ic-stat__delta--down">2 GB less</dd></div>
    <div class="ic-stat"><dt class="ic-stat__label">Backups</dt><dd class="ic-stat__value">7</dd></div>
  </dl>
  <p>Skeletons hold the place of content that is still loading.</p>
  <div class="ic-cluster" aria-hidden="true"><span class="ic-skeleton ic-skeleton--circle"></span><span style="flex:1"><span class="ic-skeleton ic-skeleton--text"></span><br><span class="ic-skeleton ic-skeleton--text" style="inline-size:60%"></span></span></div>
</div>
</section>
<script>
document.querySelectorAll("[data-site-toggle]").forEach((b) => b.addEventListener("click", () => b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"))));
document.querySelectorAll("[data-site-one]").forEach((b) => b.addEventListener("click", () => {
  b.parentElement.querySelectorAll("[data-site-one]").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
}));
document.querySelectorAll("[data-site-radio]").forEach((b) => b.addEventListener("click", () => {
  b.parentElement.querySelectorAll("[data-site-radio]").forEach((o) => o.setAttribute("aria-checked", String(o === b)));
}));
</script>
"""


def tokens_page(everything, report):
    rows = []
    for path, t in everything.items():
        if path.startswith("color.palette."):
            continue
        if "modes" in t:
            value = " · ".join("%s %s" % (m, v) for m, v in t["modes"].items())
            chip = '<span class="site-dot" style="background:var(%s)"></span>' % t["css"]
        else:
            v = t["value"]
            value = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
            chip = ""
        rows.append("<tr><td><code>%s</code></td><td><code>%s</code></td><td>%s<small>%s</small></td><td>%s</td></tr>"
                    % (e(path), e(t["css"]), chip, e(value if len(value) < 120 else value[:117] + "…"), e(t["description"] or "")))
    checks = []
    for mode, pairs in report.items():
        bad = [p for p in pairs if not p["ok"]]
        worst = min(pairs, key=lambda p: p["ratio"] / p["needs"])
        checks.append("<li><b>%s</b>: %d pairs, %s; closest is %s on %s at %.2f:1 (needs %g:1)</li>"
                      % (e(mode), len(pairs), "all fine" if not bad else "%d too faint" % len(bad), e(worst["fg"]), e(worst["bg"]), worst["ratio"], worst["needs"]))
    return """
<h1>Tokens</h1>
<p class="site-lede">Every value in Icyus is a token, in the <a href="https://www.designtokens.org/">design token format</a> (DTCG).
Download them for your own tools:</p>
<div class="ic-cluster">
  <a class="ic-button ic-button--tonal" href="assets/icyus.tokens.json" download>All tokens (JSON)</a>
  <a class="ic-button" href="assets/icyus.css" download>CSS</a>
  <a class="ic-button" href="assets/icyus.lua" download>Lua</a>
</div>
<section class="site-section"><h2>Readable everywhere</h2>
<p>Each time Icyus is built, it checks that text and important shapes stand out enough from what's behind them, in
all six colour modes (light, dark, both high-contrast modes, and OLED black with and without high contrast) and with 24 different accents. If any pair is too faint, the build stops.</p>
<ul>%s</ul></section>
<section class="site-section"><h2>All tokens</h2>
<div class="site-table-wrap"><table class="ic-table site-tokens"><thead><tr><th>Token</th><th>CSS</th><th>Value</th><th>What it's for</th></tr></thead>
<tbody>%s</tbody></table></div></section>
""" % ("".join(checks), "".join(rows))


def versions_page(root, version):
    path = root / "site" / "versions.json"
    versions = json.loads(path.read_text()) if path.exists() else []
    items = ['<li class="ic-card site-version-card"><div class="ic-card__body"><h3>Latest</h3><p>This site, as it is now (version %s and anything newer).</p></div></li>' % e(version)]
    for v in versions:
        items.append('<li class="ic-card site-version-card"><div class="ic-card__body"><h3>%s</h3><p>Released %s.</p>'
                     '<a class="ic-button ic-button--sm" href="%s">Open its site</a></div></li>' % (e(v["version"]), e(v["date"]), e(v["path"] + "index.html")))
    changelog = (root / "CHANGELOG.md").read_text() if (root / "CHANGELOG.md").exists() else ""
    return """
<h1>Versions</h1>
<p class="site-lede">Each released version of Icyus keeps a copy of its site, so you can always see how a version looked.
Version numbers follow <a href="https://semver.org/">semantic versioning</a>: the first number goes up when something
changes in a way that could break your work.</p>
<ul class="site-versions" data-ic-arrive>%s</ul>
<section class="site-section"><h2>What changed</h2><pre class="site-changelog">%s</pre></section>
""" % ("".join(items), e(changelog))


SITE_CSS = """
.site { display: grid; grid-template-columns: auto 1fr; min-block-size: 100svh; }
.site-nav { position: sticky; inset-block-start: 0; }
.site-brand { display: flex; align-items: center; gap: var(--ic-space-3); color: inherit; text-decoration: none; font-weight: var(--ic-weight-heavy); }
.site-mark { inline-size: 28px; block-size: 28px; border-radius: 50%; border-start-end-radius: var(--ic-shape-drift);
  background: linear-gradient(135deg, var(--ic-color-gradient-dawn)); }
.site-icon { inline-size: 20px; block-size: 20px; flex: none; }
.site-version { margin: 0; padding: var(--ic-space-3) var(--ic-space-4); color: var(--ic-color-on-surface-variant); font: var(--ic-type-body-sm); }
.site-main { min-inline-size: 0; padding: var(--ic-space-4) clamp(16px, 4vw, 56px) var(--ic-space-20); max-inline-size: 1100px; box-sizing: border-box; }
.site-main > h1 { margin-block: var(--ic-space-6) var(--ic-space-3); }
.site-top { display: flex; justify-content: flex-end; position: sticky; inset-block-start: 0; z-index: 2; padding-block: var(--ic-space-2); }
.site-settings { inline-size: 20rem; max-inline-size: 20rem; padding: var(--ic-space-4); position-area: block-end span-inline-start; }
.site-settings p { margin: var(--ic-space-4) 0 var(--ic-space-2); color: var(--ic-color-on-surface-variant); }
.site-settings p:first-child { margin-block-start: 0; }
.site-settings .ic-button-group { display: flex; }
.site-settings .ic-button-group > .ic-button { flex: 1; padding-inline: var(--ic-space-2); }
.site-accents { display: flex; flex-wrap: wrap; gap: var(--ic-space-2); }
.site-accent { position: relative; inline-size: 32px; block-size: 32px; padding: 0; border: 0; border-radius: 50%; cursor: pointer;
  background: var(--c); box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.12);
  transition: border-radius var(--ic-spring-default-duration) var(--ic-spring-default), scale var(--ic-spring-fast-duration) var(--ic-spring-fast); }
.site-accent:hover { scale: 1.08; }
.site-accent[aria-pressed="true"] { border-start-end-radius: var(--ic-shape-xs); box-shadow: 0 0 0 2px var(--ic-color-surface-container), 0 0 0 4px var(--ic-color-on-surface); }
.site-accent--default { background: conic-gradient(from 200deg, #3b63b0, #9a6b00, #3b63b0); }
.site-accent--any { background: conic-gradient(red, yellow, lime, cyan, blue, magenta, red); overflow: hidden; }
.site-accent--any input { opacity: 0; inline-size: 100%; block-size: 100%; cursor: pointer; }
.site-hero { padding: clamp(24px, 5vw, 64px); margin-block-start: var(--ic-space-2); border-radius: var(--ic-shape-2xl); border-start-end-radius: var(--ic-shape-md); }
.site-hero h1 { margin-block: var(--ic-space-2) var(--ic-space-4); }
.site-lede { max-inline-size: 62ch; font: var(--ic-type-body-lg); color: var(--ic-color-on-surface-variant); margin-block-end: var(--ic-space-6); }
.site-section { margin-block-start: var(--ic-space-12); }
.site-section > h2 { margin-block-end: var(--ic-space-4); }
.site-section > p, .site-section > ul { max-inline-size: 70ch; }
.site-section .ic-cluster + .ic-cluster { margin-block-start: var(--ic-space-3); }
.site-sub { margin-block: var(--ic-space-8) var(--ic-space-3); }
.site-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: var(--ic-space-4); }
.site-grid .ic-card__body p { margin: 0; color: var(--ic-color-on-surface-variant); }
.site-code { padding: var(--ic-space-4); border-radius: var(--ic-shape-md); background: var(--ic-color-surface-container); overflow-x: auto; }
.site-play-grid { display: grid; grid-template-columns: minmax(280px, 1fr) minmax(280px, 1fr); gap: var(--ic-space-4); align-items: start; }
.site-play-controls .ic-stack { gap: var(--ic-space-3); }
/* the hue slider shows the wheel itself, at the current colourfulness */
.site-hue::-webkit-slider-runnable-track {
  background: linear-gradient(to right in oklch longer hue, oklch(0.62 0.14 0), oklch(0.62 0.14 359.9));
}
.site-hue::-moz-range-track {
  background: linear-gradient(to right in oklch longer hue, oklch(0.62 0.14 0), oklch(0.62 0.14 359.9));
}
.site-play-pick { inline-size: 40px; block-size: 40px; }
.site-play-code { margin: 0; white-space: pre-wrap; }
.site-play-preview { background: var(--ic-color-surface); }
.site-play-focus { padding: var(--ic-space-1) var(--ic-space-3); border-radius: var(--ic-shape-sm); outline: 2px solid var(--ic-color-signal); outline-offset: 2px; font: var(--ic-type-label-lg); }
.site-play-chip { padding: var(--ic-space-1) var(--ic-space-3); border-radius: var(--ic-shape-sm); font: var(--ic-type-label-lg); }
@media (max-width: 900px) { .site-play-grid { grid-template-columns: 1fr; } }
.site-swatches { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: var(--ic-space-3); }
.site-swatch { display: flex; gap: var(--ic-space-3); align-items: flex-start; }
.site-swatch p { margin: var(--ic-space-1) 0 0; font: var(--ic-type-body-sm); color: var(--ic-color-on-surface-variant); }
.swatch-chip { flex: none; display: grid; place-items: center; inline-size: 56px; block-size: 56px; border-radius: var(--ic-shape-md);
  box-shadow: inset 0 0 0 1px var(--ic-color-rim); font: var(--ic-type-title-md); }
.site-palettes { display: grid; gap: var(--ic-space-2); }
.site-palette { display: grid; grid-template-columns: 9rem 1fr; align-items: center; gap: var(--ic-space-3); }
.site-tones { display: flex; block-size: 40px; border-radius: var(--ic-shape-sm); overflow: hidden; box-shadow: inset 0 0 0 1px var(--ic-color-rim); }
.site-tones span { flex: 1; }
.site-type { display: grid; gap: var(--ic-space-6); }
.site-type-row { display: grid; grid-template-columns: 14rem 1fr; gap: var(--ic-space-6); align-items: baseline;
  padding-block-end: var(--ic-space-6); border-block-end: 1px solid var(--ic-color-outline-variant); }
.site-type-row p { margin: var(--ic-space-1) 0 0; }
.site-shapes { display: flex; flex-wrap: wrap; gap: var(--ic-space-4); margin-block: var(--ic-space-4) var(--ic-space-6); }
.site-shape { display: grid; justify-items: center; gap: var(--ic-space-1); }
.site-shape span { inline-size: 72px; block-size: 72px; background: var(--ic-color-primary-container); box-shadow: inset 0 0 0 1px var(--ic-color-rim); }
.site-shape small { color: var(--ic-color-on-surface-variant); }
.site-press-card { padding: var(--ic-space-4) var(--ic-space-6); font: var(--ic-type-label-lg); }
.site-springs { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: var(--ic-space-4); margin-block-end: var(--ic-space-4); }
.site-spring h3 { margin-block-end: var(--ic-space-2); }
.site-spring p { color: var(--ic-color-on-surface-variant); margin-block-start: 0; }
.site-track { position: relative; block-size: 32px; margin-block: var(--ic-space-3); border-radius: var(--ic-shape-full); background: var(--ic-color-surface-container-highest); }
.site-track span { position: absolute; inset-block: 4px; inset-inline-start: 4px; inline-size: 24px; border-radius: 50%;
  background: var(--ic-color-primary); transition-property: inset-inline-start; }
.site-springs.go .site-track span { inset-inline-start: calc(100% - 28px); }
.site-panel { padding: var(--ic-space-6) var(--ic-space-2); }
.site-tokens td { vertical-align: top; font: var(--ic-type-body-sm); }
.site-tokens small { display: block; color: var(--ic-color-on-surface-variant); word-break: break-word; font-family: var(--ic-font-mono); }
.site-table-wrap { overflow-x: auto; }
.site-dot { display: inline-block; inline-size: 16px; block-size: 16px; border-radius: 50%; box-shadow: inset 0 0 0 1px var(--ic-color-rim); margin-block-end: 4px; }
.site-versions { display: grid; gap: var(--ic-space-3); padding: 0; list-style: none; }
.site-versions h3 { margin-block-end: var(--ic-space-1); }
.site-versions p { margin: 0 0 var(--ic-space-3); color: var(--ic-color-on-surface-variant); }
.site-changelog { white-space: pre-wrap; font: var(--ic-type-body-md); padding: var(--ic-space-4); border-radius: var(--ic-shape-lg); background: var(--ic-color-surface-container-low); }
@media (max-width: 760px) {
  .site { grid-template-columns: 1fr; }
  /* on a phone the pages are one scrolling row at the top */
  .site-nav { position: static; inline-size: auto; block-size: auto; flex-direction: row; align-items: center; overflow-x: auto; padding: var(--ic-space-2); }
  .site-nav .ic-nav__brand { margin: 0; padding-inline: var(--ic-space-2); flex: none; }
  .site-nav .ic-nav__list { flex-direction: row; }
  .site-nav .ic-nav__item { white-space: nowrap; }
  .site-nav .site-version, .site-nav .ic-nav__spacer { display: none; }
  .site-type-row { grid-template-columns: 1fr; }
}
"""


def build_site(root, version, tokens, everything, report):
    site = root / "site"
    site.mkdir(exist_ok=True)
    assets = site / "assets"
    if assets.exists():
        shutil.rmtree(assets)
    shutil.copytree(root / "dist", assets, ignore=shutil.ignore_patterns("tokens"))
    (assets / "site.css").write_text(SITE_CSS.lstrip())
    bodies = {
        "index.html": index_page(version),
        "color.html": color_page(tokens, everything),
        "type.html": type_page(tokens, everything),
        "shape-motion.html": shape_motion_page(everything),
        "components.html": components_page(),
        "tokens.html": tokens_page(everything, report),
        "versions.html": versions_page(root, version),
    }
    for file, title, _ in PAGES:
        (site / file).write_text(page(file, title, bodies[file], version))
