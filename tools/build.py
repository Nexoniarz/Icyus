#!/usr/bin/env python3
"""Builds Icyus from its tokens (tokens/*.tokens.json, the Design Tokens format 2025.10).

    python3 tools/build.py                 palettes, dist/ (CSS, tokens, Lua), the site, the checks
    python3 tools/build.py check           only the checks (contrast), nothing written
    python3 tools/build.py release 2.1.0   build, then keep this version: VERSION, the site's
                                           snapshot in site/v/2.1.0/, versions.json and a git tag

What it makes:
    tokens/generated/palette.tokens.json   a tonal palette of each seed colour
    dist/icyus.css                         tokens as custom properties, every mode, the components
    dist/icyus.js                          the behaviour (menus, pickers, dialogs, tabs)
    dist/motion.js                         the ripple and the one-after-another entrances
    dist/fonts/                            Mona Sans and Mona Sans Mono
    dist/tokens/<mode>.tokens.json         every token resolved, one file per colour mode
    dist/icyus.tokens.json                 all of it in one file, with CSS names
    dist/icyus.lua                         the roles and sizes for apps that draw their own windows
    dist/contrast.json                     every text and colour pair checked, per mode
    site/                                  the documentation site (tools/site.py)

No dependencies: Python 3.10 or later."""
import copy, json, math, pathlib, re, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOKENS = ROOT / "tokens"
DIST = ROOT / "dist"
MODES = ["light", "dark", "light-contrast", "dark-contrast"]
# OLED black: dark mode (standard or high contrast) on true black. Only the background roles change.
BLACK_MODES = ["dark-black", "dark-contrast-black"]
TONES = [0, 4, 6, 8, 10, 12, 14, 17, 20, 22, 24, 30, 35, 40, 50, 60, 70, 80, 85, 86, 87, 88, 90, 92, 94, 95, 96, 98, 99, 100]


# ---- colour ----------------------------------------------------------------------------------

def oklch_to_srgb(l, c, h):
    """OKLCH to sRGB (0-1, may be out of gamut)."""
    a, b = c * math.cos(math.radians(h)), c * math.sin(math.radians(h))
    l_ = (l + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (l - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (l - 0.0894841775 * a - 1.2914855480 * b) ** 3
    lin = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
           -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
           -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
    gamma = lambda v: 12.92 * v if abs(v) <= 0.0031308 else math.copysign(1.055 * abs(v) ** (1 / 2.4) - 0.055, v)
    return tuple(gamma(v) for v in lin)


def in_gamut(rgb, eps=1e-4):
    return all(-eps <= v <= 1 + eps for v in rgb)


# The most chroma a tone may have: about what fits sRGB for most hues, so the browser (which
# works the palettes out itself, from --ic-seed) and this file agree. Between tones: linear.
CHROMA_CAP = {0: 0, 4: 0.03, 6: 0.04, 8: 0.05, 10: 0.06, 12: 0.07, 14: 0.075, 17: 0.085, 20: 0.095, 22: 0.1, 24: 0.105,
              30: 0.12, 35: 0.13, 40: 0.145, 50: 0.16, 60: 0.16, 70: 0.15, 80: 0.12, 85: 0.1, 86: 0.095, 87: 0.09,
              88: 0.085, 90: 0.07, 92: 0.055, 94: 0.042, 95: 0.035, 96: 0.028, 98: 0.014, 99: 0.007, 100: 0}


def tone_lightness(tone):
    """OKLab lightness for a tone (0 black to 100 white), the tone read as CIE L*: so tone 40 is
    as light in every palette, and tones mean what they mean in Material."""
    y = ((tone + 16) / 116) ** 3 if tone > 8 else tone / 903.3  # relative luminance from L*
    return y ** (1 / 3)  # OKLab L is about the cube root of luminance


def tone_chroma(tone, seed_chroma, derive):
    """A palette's chroma at a tone, from the accent's chroma (see color.seed.tokens.json)."""
    c = seed_chroma * derive.get("chroma", 1)
    c = max(derive.get("chromaMin", 0), min(c, derive.get("chromaMax", 1), CHROMA_CAP[tone]))
    return c


def tone_color(tone, chroma, hue):
    """The colour of a palette at a tone, chroma lowered until it fits sRGB."""
    if tone <= 0:
        return "#000000"
    if tone >= 100:
        return "#ffffff"
    l = tone_lightness(tone)
    lo, hi = 0.0, chroma
    if not in_gamut(oklch_to_srgb(l, hi, hue)):
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if in_gamut(oklch_to_srgb(l, mid, hue)) else (lo, mid)
        chroma = lo
    r, g, b = (min(1, max(0, v)) for v in oklch_to_srgb(l, chroma, hue))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def luminance(hex_):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ---- springs ---------------------------------------------------------------------------------

def spring_linear(stiffness, damping, duration_ms, samples=28):
    """A damped spring from 0 to 1 (mass 1), as a CSS linear() easing over duration_ms."""
    w0 = math.sqrt(stiffness)
    t_end = duration_ms / 1000
    def x(t):
        if damping < 1:
            wd = w0 * math.sqrt(1 - damping * damping)
            return 1 - math.exp(-damping * w0 * t) * (math.cos(wd * t) + damping * w0 / wd * math.sin(wd * t))
        return 1 - math.exp(-w0 * t) * (1 + w0 * t)
    points = ["0"]
    for i in range(1, samples):
        p = i / samples
        points.append("%s %d%%" % (("%.3f" % x(p * t_end)).rstrip("0").rstrip("."), round(p * 100)))
    points.append("1")
    return "linear(%s)" % ", ".join(points)


# ---- tokens ----------------------------------------------------------------------------------

def load_tree():
    tree = {}
    files = sorted(TOKENS.glob("*.tokens.json")) + sorted((TOKENS / "generated").glob("*.tokens.json"))
    for path in files:
        merge(tree, json.loads(path.read_text()))
    return tree


def merge(into, other):
    for k, v in other.items():
        if isinstance(v, dict) and isinstance(into.get(k), dict):
            merge(into[k], v)
        else:
            into[k] = v


def flatten(tree):
    """Every token: path -> {type, value, extensions, description}, with $type inherited."""
    out = {}
    def walk(node, path, inherited):
        kind = node.get("$type", inherited)
        if "$value" in node:
            out[".".join(path)] = {"type": kind, "value": node["$value"], "extensions": node.get("$extensions", {}),
                                   "description": node.get("$description", "")}
            return
        for k, v in node.items():
            if not k.startswith("$") and isinstance(v, dict):
                walk(v, path + [k], kind)
    walk(tree, [], None)
    return out


ALIAS = re.compile(r"^\{([^{}]+)\}$")


def mode_value(token, mode):
    """The token's value in a mode: its $value, or the mode's from dev.icyus.modes."""
    if mode.endswith("-black"):
        black = token["extensions"].get("dev.icyus.black")
        if black is not None:
            return black
        mode = mode[:-len("-black")]
    modes = token["extensions"].get("dev.icyus.modes", {})
    return modes.get(mode, token["value"])


def resolve(value, tokens, mode, seen=()):
    if isinstance(value, str):
        m = ALIAS.match(value)
        if m:
            name = m.group(1)
            if name in seen:
                sys.exit("icyus: alias loop at " + name)
            if name not in tokens:
                sys.exit("icyus: no token " + name)
            return resolve(mode_value(tokens[name], mode), tokens, mode, seen + (name,))
        return value
    if isinstance(value, list):
        return [resolve(v, tokens, mode, seen) for v in value]
    if isinstance(value, dict):
        if "colorSpace" in value:
            return color_hex(value)
        return {k: resolve(v, tokens, mode, seen) for k, v in value.items()}
    return value


def color_hex(value):
    if value.get("hex"):
        return value["hex"]
    if value["colorSpace"] == "oklch":
        return tone_color_exact(*value["components"])
    if value["colorSpace"] == "srgb":
        return "#%02x%02x%02x" % tuple(round(v * 255) for v in value["components"])
    sys.exit("icyus: colour space " + value["colorSpace"] + " is not supported")


def tone_color_exact(l, c, h):
    r, g, b = (min(1, max(0, v)) for v in oklch_to_srgb(l, c, h))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def seeds():
    return {k: v for k, v in json.loads((TOKENS / "color.seed.tokens.json").read_text())["color"]["seed"].items()
            if not k.startswith("$")}


def palettes_for(accent=None):
    """Every palette's tones as hex: from the seeds, with the accent (l, c, h) replaced if given."""
    all_seeds = seeds()
    primary = accent or tuple(all_seeds["primary"]["$value"]["components"])
    out = {}
    for name, token in all_seeds.items():
        derive = token.get("$extensions", {}).get("dev.icyus.derive")
        if name == "primary":
            c, h, derive = primary[1], primary[2], {}
        elif derive:
            c, h = primary[1], (primary[2] + derive.get("hue", 0)) % 360
        else:
            _, c, h = token["$value"]["components"]
            derive = {}
        out[name] = {t: tone_color(t, tone_chroma(t, c, derive), h) for t in TONES}
    return out


def make_palettes():
    """tokens/generated/palette.tokens.json: each seed's tonal palette, for the default accent."""
    palette = {"$type": "color"}
    for name, tones in palettes_for().items():
        palette[name] = {str(t): {"$value": {"colorSpace": "srgb", "components": [round(int(h[i:i + 2], 16) / 255, 4) for i in (1, 3, 5)],
                                             "hex": h}} for t, h in tones.items()}
    doc = {"$description": "Generated by tools/build.py from color.seed.tokens.json: do not edit. Tone 0 is black, 100 white; tones are CIE L*, so a tone means the same lightness in every palette.",
           "color": {"palette": palette}}
    out = TOKENS / "generated" / "palette.tokens.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(doc, indent=1) + "\n")


# ---- CSS -------------------------------------------------------------------------------------

def css_name(path):
    p = path.split(".")
    if p[:2] == ["color", "role"]:
        p = ["color"] + p[2:]
    elif p[:2] == ["color", "palette"]:
        p = ["palette"] + p[2:]
    elif p[0] == "motion":
        p = p[1:]
        if p[0] == "duration":
            pass
    elif p[0] == "font" and p[1] == "family":
        p = ["font"] + p[2:]
    elif p[0] == "font" and p[1] == "weight":
        p = ["weight"] + p[2:]
    elif p[0] == "density":
        p = p[1:]
    return "--ic-" + "-".join(p)


def dim(v):
    if isinstance(v, dict) and "unit" in v:
        n = v["value"]
        return ("%g" % n) + v["unit"]
    return str(v)


def css_value(token, path, tokens, mode):
    """A token's value in CSS. An alias to another token that is itself a custom property stays a
    var(), so modes switch by changing only what they change."""
    raw = mode_value(token, mode)
    if isinstance(raw, str) and ALIAS.match(raw):
        target = ALIAS.match(raw).group(1)
        return "var(%s)" % css_name(target)
    value = resolve(raw, tokens, mode)
    kind = token["type"]
    if kind == "color":
        return value
    if kind == "dimension":
        return dim(value)
    if kind == "duration":
        return dim(value)
    if kind == "cubicBezier":
        return "cubic-bezier(%s)" % ", ".join("%g" % v for v in value)
    if kind == "number" or kind == "fontWeight":
        return "%g" % value
    if kind == "fontFamily":
        return ", ".join('"%s"' % f if " " in f else f for f in value)
    if kind == "shadow":
        layers = value if isinstance(value, list) else [value]
        return ", ".join("%s %s %s %s %s" % (dim(l["offsetX"]), dim(l["offsetY"]), dim(l["blur"]), dim(l["spread"]), l["color"]) for l in layers)
    if kind == "gradient":
        stops = []
        for stop, src in zip(value, raw):
            c = src["color"]
            color = "var(%s)" % css_name(ALIAS.match(c).group(1)) if isinstance(c, str) and ALIAS.match(c) else stop["color"]
            stops.append("%s %g%%" % (color, stop["position"] * 100))
        return ", ".join(stops)
    if kind == "typography":
        return None  # written as several properties, below
    return json.dumps(value)


def typography_vars(path, token, tokens):
    v = resolve(token["value"], tokens, "light")
    name = css_name(path)
    family = "var(--ic-font-sans)" if "sans" in str(token["value"]["fontFamily"]) else "var(--ic-font-mono)"
    width = token["extensions"].get("dev.icyus.width", 100)
    return {
        name: "%g %s/%g %s" % (v["fontWeight"], dim(v["fontSize"]), v["lineHeight"], family),
        name + "-size": dim(v["fontSize"]),
        name + "-weight": "%g" % v["fontWeight"],
        name + "-line": "%g" % v["lineHeight"],
        name + "-tracking": "%gem" % v["letterSpacing"]["value"],  # rem in the tokens, em in CSS: it follows the size
        name + "-width": "%g%%" % width,
    }


def block(selector, decls, indent="  "):
    body = "\n".join("%s%s: %s;" % (indent, k, v) for k, v in decls.items())
    return "%s {\n%s\n%s}" % (selector, body, indent[:-2])


def palette_css():
    """Each palette tone as a CSS relative colour, worked out by the browser from --ic-seed (the
    accent: change it and every palette follows) or the error and success seeds."""
    out = {}
    for name, token in seeds().items():
        derive = token.get("$extensions", {}).get("dev.icyus.derive")
        source = "--ic-seed" if name == "primary" or derive else "--ic-seed-" + name
        derive = derive or {}
        for t in TONES:
            var = "--ic-palette-%s-%d" % (name, t)
            if t == 0:
                out[var] = "#000000"
                continue
            if t == 100:
                out[var] = "#ffffff"
                continue
            factor = derive.get("chroma", 1)
            chroma = "c" if factor == 1 else "calc(c * %g)" % factor
            top = min(derive.get("chromaMax", 1), CHROMA_CAP[t])
            low = derive.get("chromaMin", 0)
            # the second colour's turn round the wheel can be changed live: --ic-turn (degrees, no unit)
            hue = "h" if not derive.get("hue") else ("calc(h + var(--ic-turn, %g))" % derive["hue"] if name == "tertiary" else "calc(h + %g)" % derive["hue"])
            out[var] = "oklch(from var(%s) %.4f clamp(%g, %s, %g) %s)" % (source, tone_lightness(t), low, chroma, top, hue)
    return out


def build_css(tokens, version):
    base, modes = {}, {m: {} for m in MODES}
    compact, black = {}, {}
    all_seeds = seeds()
    base["--ic-seed"] = color_hex(all_seeds["primary"]["$value"])
    for name in ("error", "success"):
        base["--ic-seed-" + name] = color_hex(all_seeds[name]["$value"])
    base.update(palette_css())
    for path, token in tokens.items():
        if path.startswith("color.seed.") or path.startswith("color.palette."):
            continue  # the seeds and palettes are above, as the browser works them out
        if token["type"] == "typography":
            base.update(typography_vars(path, token, tokens))
            continue
        name = css_name(path)
        base[name] = css_value(token, path, tokens, "light")
        if path.startswith("color.role."):
            for m in MODES[1:]:
                modes[m][name] = css_value(token, path, tokens, m)
            if "dev.icyus.black" in token["extensions"]:
                black[name] = css_value(token, path, tokens, "dark-black")
        if path.startswith("density."):
            compact[name] = dim(token["extensions"]["dev.icyus.modes"]["compact"])
        if path.startswith("motion.spring."):
            s = token["extensions"]["dev.icyus.spring"]
            base[name + "-duration"] = dim(token["value"])
            base[name] = spring_linear(s["stiffness"], s["damping"], token["value"]["value"])
    # Productive motion (and reduced motion): no springs, quick and plain.
    productive = {}
    for key in ("fast", "default", "slow"):
        productive["--ic-spring-" + key] = "var(--ic-easing-standard)"
    productive["--ic-spring-fast-duration"] = "var(--ic-duration-quick)"
    productive["--ic-spring-default-duration"] = "var(--ic-duration-short)"
    productive["--ic-spring-slow-duration"] = "var(--ic-duration-medium)"

    roles_light = {k: v for k, v in base.items() if k.startswith("--ic-color-")}
    other = {k: v for k, v in base.items() if not k.startswith("--ic-color-")}
    out = ["/* Icyus %s: Polar Dawn. Built by tools/build.py from tokens/ (Design Tokens 2025.10). Apache-2.0;\n"
           "   Mona Sans under the SIL Open Font License 1.1 (fonts/OFL-MonaSans.txt). */\n" % version]
    out.append((ROOT / "src" / "fonts.css").read_text())
    out.append("/* ---- tokens ---- */\n")
    out.append(block(":root", dict(other, **{"color-scheme": "light"}, **roles_light)))
    dark = dict(modes["dark"], **{"color-scheme": "dark"})
    lc = dict(modes["light-contrast"], **{"color-scheme": "light"})
    dc = dict(modes["dark-contrast"], **{"color-scheme": "dark"})
    # Dark: by the system unless data-theme says light; or data-theme="dark".
    out.append("@media (prefers-color-scheme: dark) {\n  " + block(':root:not([data-theme="light"])', dark, "    ") + "\n}")
    out.append(block(':root[data-theme="dark"]', dark))
    # High contrast: data-contrast="high", or the system's "more contrast" unless data-contrast="standard".
    # Light then dark, the same specificity each, so dark (later) wins wherever both match.
    out.append(block(':root[data-contrast="high"]:not([data-theme="dark"])', lc))
    out.append("@media (prefers-contrast: more) {\n  " + block(':root:not([data-contrast="standard"]):not([data-theme="dark"])', lc, "    ") + "\n}")
    out.append(block(':root[data-contrast="high"][data-theme="dark"]', dc))
    out.append("@media (prefers-color-scheme: dark) {\n  " + block(':root[data-contrast="high"]:not([data-theme="light"])', dc, "    ") + "\n}")
    out.append("@media (prefers-contrast: more) {\n  " + block(':root:not([data-contrast="standard"])[data-theme="dark"]', dc, "    ") + "\n}")
    out.append("@media (prefers-contrast: more) and (prefers-color-scheme: dark) {\n  " +
               block(':root:not([data-contrast="standard"]):not([data-theme="light"])', dc, "    ") + "\n}")
    # OLED black (data-black on <html>): whenever the page is dark. Last, so it wins over dark and
    # high-contrast dark at the same specificity.
    out.append(block(':root[data-black][data-theme="dark"]', black))
    out.append("@media (prefers-color-scheme: dark) {\n  " + block(':root[data-black]:not([data-theme="light"])', black, "    ") + "\n}")
    out.append(block('[data-density="compact"]', compact))
    out.append(block('[data-motion="productive"]', productive))
    out.append("@media (prefers-reduced-motion: reduce) {\n  " + block(":root", productive, "    ") + "\n}")
    for part in ["base.css", "button.css", "card.css", "field.css", "selection.css", "nav.css",
                 "menu.css", "dialog.css", "parts.css", "pickers.css", "extras.css"]:
        out.append("\n/* ---- %s ---- */\n" % part[:-4] + (ROOT / "src" / "components" / part).read_text())
    return "\n".join(out) + "\n", base, modes


# ---- other outputs ---------------------------------------------------------------------------

def resolved_tree(tree, tokens, mode):
    """The token tree with every value resolved for a mode (colours as hex)."""
    tree = copy.deepcopy(tree)
    def walk(node, path):
        if "$value" in node:
            token = tokens[".".join(path)]
            node["$value"] = resolve(mode_value(token, mode), tokens, mode)
            node.pop("$extensions", None) if "dev.icyus.modes" in node.get("$extensions", {}) else None
            return
        for k, v in list(node.items()):
            if not k.startswith("$") and isinstance(v, dict):
                walk(v, path + [k])
    walk(tree, [])
    return tree


def lua_out(tokens, version):
    lines = ["-- Icyus %s, for apps that draw their own windows: generated by tools/build.py." % version,
             "-- Colours are 0xRRGGBBAA; sizes are pixels; durations seconds.", "local icyus = { version = %s, roles = {} }" % json.dumps(version)]
    for mode in MODES + BLACK_MODES:
        lines.append("icyus.roles[%s] = {" % json.dumps(mode))
        for path, token in tokens.items():
            if path.startswith("color.role."):
                hex_ = resolve(mode_value(token, mode), tokens, mode)
                lines.append("  [%s] = 0x%sff," % (json.dumps(path[11:].replace("-", "_")), hex_[1:]))
        lines.append("}")
    lines.append("icyus.shape = {")
    for path, token in tokens.items():
        if path.startswith("shape."):
            lines.append("  [%s] = %g," % (json.dumps(path[6:]), token["value"]["value"]))
    lines.append("}")
    lines.append("icyus.motion = {")
    for path, token in tokens.items():
        if path.startswith("motion.duration.") or path.startswith("motion.spring."):
            key = path.split(".", 1)[1].replace(".", "_")
            lines.append("  [%s] = %g," % (json.dumps(key), token["value"]["value"] / 1000))
    lines.append("}")
    lines += lua_recipe(tokens)
    lines.append("return icyus")
    return "\n".join(lines) + "\n"


def lua_recipe(tokens):
    """The colour recipe in Lua, so an app can work the roles out from any accent, the same way
    the CSS does: icyus.roles_for(accent, mode[, turn])."""
    out = ["", "-- The recipe: every role is a tone of a palette; the palettes come from the accent.",
           "icyus.tones = {%s}" % ", ".join(map(str, TONES)),
           "icyus.chroma_cap = {%s}" % ", ".join("[%d] = %g" % (t, CHROMA_CAP[t]) for t in TONES),
           "icyus.seeds = {"]
    for name, token in seeds().items():
        derive = token.get("$extensions", {}).get("dev.icyus.derive")
        if name == "primary":
            out.append("  [%s] = { hue = 0, chroma = 1 }," % json.dumps(name))
        elif derive:
            out.append("  [%s] = { hue = %g, chroma = %g, max = %g, min = %g%s }," % (
                json.dumps(name), derive.get("hue", 0), derive.get("chroma", 1), derive.get("chromaMax", 1),
                derive.get("chromaMin", 0), ", turn = true" if name == "tertiary" else ""))
        else:
            l, c, h = token["$value"]["components"]
            out.append("  [%s] = { fixed = { %g, %g, %g } }," % (json.dumps(name), l, c, h))
    out.append("}")
    out.append("icyus.recipe = {}")
    for mode in MODES + BLACK_MODES:
        out.append("icyus.recipe[%s] = {" % json.dumps(mode))
        for path, token in tokens.items():
            if path.startswith("color.role."):
                ref = ALIAS.match(mode_value(token, mode)).group(1).split(".")
                out.append("  [%s] = { %s, %s }," % (json.dumps(path[11:].replace("-", "_")), json.dumps(ref[2]), ref[3]))
        out.append("}")
    out.append(LUA_FUNCTIONS)
    return out


LUA_FUNCTIONS = r'''
local function lightness(t)  -- OKLab lightness of a tone (CIE L*)
  local y = t > 8 and ((t + 16) / 116) ^ 3 or t / 903.3
  return y ^ (1 / 3)
end
local function gamma(v)
  if math.abs(v) <= 0.0031308 then return 12.92 * v end
  local s = v < 0 and -1 or 1
  return s * (1.055 * math.abs(v) ^ (1 / 2.4) - 0.055)
end
local function oklch_rgb(l, c, h)  -- h in degrees; sRGB 0-1, maybe outside
  local a, b = c * math.cos(math.rad(h)), c * math.sin(math.rad(h))
  local L = (l + 0.3963377774 * a + 0.2158037573 * b) ^ 3
  local M = (l - 0.1055613458 * a - 0.0638541728 * b) ^ 3
  local S = (l - 0.0894841775 * a - 1.2914855480 * b) ^ 3
  return gamma(4.0767416621 * L - 3.3077115913 * M + 0.2309699292 * S),
         gamma(-1.2684380046 * L + 2.6097574011 * M - 0.3413193965 * S),
         gamma(-0.0041960863 * L - 0.7034186147 * M + 1.7076147010 * S)
end
local function fits(r, g, b) local e = 1e-4 return r >= -e and g >= -e and b >= -e and r <= 1 + e and g <= 1 + e and b <= 1 + e end
local function byte(v) return math.floor(math.max(0, math.min(1, v)) * 255 + 0.5) end

-- A palette's colour at a tone (0 black to 100 white), its chroma lowered until it fits sRGB.
function icyus.tone(t, c, h)
  if t <= 0 then return 0x000000ff end
  if t >= 100 then return 0xffffffff end
  local l = lightness(t)
  if not fits(oklch_rgb(l, c, h)) then
    local lo, hi = 0, c
    for _ = 1, 24 do
      local mid = (lo + hi) / 2
      if fits(oklch_rgb(l, mid, h)) then lo = mid else hi = mid end
    end
    c = lo
  end
  local r, g, b = oklch_rgb(l, c, h)
  return (byte(r) << 24) | (byte(g) << 16) | (byte(b) << 8) | 0xff
end

-- An 0xRRGGBBAA colour's OKLCH: lightness, chroma, hue in degrees.
function icyus.lch(rgba)
  local function lin(v) v = v / 255 if v <= 0.04045 then return v / 12.92 end return ((v + 0.055) / 1.055) ^ 2.4 end
  local function cbrt(x) return x < 0 and -((-x) ^ (1 / 3)) or x ^ (1 / 3) end
  local R, G, B = lin((rgba >> 24) & 255), lin((rgba >> 16) & 255), lin((rgba >> 8) & 255)
  local l = cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B)
  local m = cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B)
  local s = cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B)
  local a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
  local b = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
  return 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, math.sqrt(a * a + b * b), math.deg(math.atan(b, a)) % 360
end

-- Every role for an accent (0xRRGGBBAA) in a mode ("light", "dark", "light-contrast",
-- "dark-contrast", "dark-black", "dark-contrast-black"). turn: how far round the wheel the
-- second colour is, in degrees (default 165).
local cache = {}
function icyus.roles_for(accent, mode, turn)
  local key = string.format("%x/%s/%s", accent, mode, tostring(turn))
  if cache[key] then return cache[key] end
  local _, ac, ah = icyus.lch(accent)
  local tones = {}
  local function colour(palette, t)
    local id = palette .. t
    if tones[id] then return tones[id] end
    local seed = icyus.seeds[palette]
    local c, h
    if seed.fixed then
      c, h = seed.fixed[2], seed.fixed[3]
    else
      h = (ah + (seed.turn and turn or seed.hue)) % 360
      c = ac * seed.chroma
    end
    -- as the tokens say: at most its max and what the tone can hold, then at least its min
    c = math.min(c, seed.max or 1, icyus.chroma_cap[t])
    if seed.min then c = math.max(c, seed.min) end
    tones[id] = icyus.tone(t, c, h)
    return tones[id]
  end
  turn = turn or icyus.seeds.tertiary.hue
  local out = {}
  for role, ref in pairs(icyus.recipe[mode] or icyus.recipe.light) do out[role] = colour(ref[1], ref[2]) end
  cache[key] = out
  return out
end
'''



# Text on its ground must reach 4.5:1 (7:1 in the high-contrast modes); things that must be
# seen but are not text (outlines of fields, the focus ring) 3:1 (4.5:1).
TEXT_PAIRS = [("on-surface", g) for g in ["surface", "surface-container-lowest", "surface-container-low", "surface-container",
                                           "surface-container-high", "surface-container-highest"]]
TEXT_PAIRS += [("on-surface-variant", g) for g in ["surface", "surface-container-low", "surface-container", "surface-container-high",
                                                    "surface-container-highest"]]
for r in ["primary", "secondary", "tertiary", "error", "success"]:
    TEXT_PAIRS += [("on-" + r, r), ("on-%s-container" % r, r + "-container"), (r, "surface"), (r, "surface-container")]
TEXT_PAIRS += [("inverse-on-surface", "inverse-surface"), ("inverse-primary", "inverse-surface")]
SEEN_PAIRS = [("outline", "surface"), ("outline", "surface-container-low"), ("signal", "surface"), ("signal", "surface-container"),
              ("signal", "surface-container-high")]


def role_colors(tokens, mode, palettes):
    out = {}
    for path, token in tokens.items():
        if path.startswith("color.role."):
            ref = ALIAS.match(mode_value(token, mode)).group(1).split(".")  # color.palette.<name>.<tone>
            out[path[11:]] = palettes[ref[2]][int(ref[3])]
    return out


# Accents the checks try besides the default: every 30 degrees of hue, a calm and a vivid one.
TRIAL_ACCENTS = [(0.55, c, h) for h in range(0, 360, 30) for c in (0.06, 0.2)]


def check_contrast(tokens):
    """The default accent's pairs (for the report), then the same for many other accents: any
    accent a product picks must work."""
    report, failures = {}, []
    for accent in [None] + TRIAL_ACCENTS:
        palettes = palettes_for(accent)
        for mode in MODES + BLACK_MODES:
            roles = role_colors(tokens, mode, palettes)
            high = mode.endswith("contrast")
            rows = []
            for pairs, need in ((TEXT_PAIRS, 7 if high else 4.5), (SEEN_PAIRS, 4.5 if high else 3)):
                for fg, bg in pairs:
                    ratio = contrast(roles[fg], roles[bg])
                    ok = ratio >= need
                    rows.append({"fg": fg, "bg": bg, "ratio": round(ratio, 2), "needs": need, "ok": ok})
                    if not ok:
                        failures.append("%s, accent %s: %s on %s is %.2f:1, needs %g:1" % (
                            mode, "default" if accent is None else "oklch(%g %g %d)" % accent, fg, bg, ratio, need))
            if accent is None:
                report[mode] = rows
    return report, failures


def git_version():
    return (ROOT / "VERSION").read_text().strip()


def build(write=True):
    if write:
        make_palettes()
    tree = load_tree()
    tokens = flatten(tree)
    report, failures = check_contrast(tokens)
    for f in failures:
        print("contrast: " + f)
    if failures:
        sys.exit("icyus: %d colour pairs do not have enough contrast" % len(failures))
    print("contrast: %d pairs in %d modes, for the default and %d other accents: all enough" % (
        sum(len(r) for r in report.values()), len(MODES) + len(BLACK_MODES), len(TRIAL_ACCENTS)))
    if not write:
        return
    version = git_version()
    css, base, modes = build_css(tokens, version)
    DIST.mkdir(exist_ok=True)
    (DIST / "tokens").mkdir(exist_ok=True)
    (DIST / "icyus.css").write_text(css)
    if (DIST / "fonts").exists():
        shutil.rmtree(DIST / "fonts")
    shutil.copytree(ROOT / "fonts", DIST / "fonts", ignore=shutil.ignore_patterns("*.ttf"))
    shutil.copy(ROOT / "src" / "icyus.js", DIST / "icyus.js")
    for mode in MODES + BLACK_MODES:
        (DIST / "tokens" / ("%s.tokens.json" % mode)).write_text(json.dumps(resolved_tree(tree, tokens, mode), indent=2, ensure_ascii=False) + "\n")
    everything = {}
    for path, token in tokens.items():
        entry = {"type": token["type"], "css": css_name(path), "description": token["description"]}
        if token["type"] == "color" and path.startswith("color.role."):
            entry["modes"] = {m: resolve(mode_value(token, m), tokens, m) for m in MODES + BLACK_MODES}
        else:
            entry["value"] = resolve(token["value"], tokens, "light")
        if path.startswith("motion.spring."):
            entry["css-easing"] = base[css_name(path)]
        everything[path] = entry
    (DIST / "icyus.tokens.json").write_text(json.dumps({"version": version, "tokens": everything}, indent=1, ensure_ascii=False) + "\n")
    (DIST / "icyus.lua").write_text(lua_out(tokens, version))
    (DIST / "contrast.json").write_text(json.dumps(report, indent=1) + "\n")
    shutil.copy(ROOT / "src" / "motion.js", DIST / "motion.js")
    import importlib.util  # tools/site.py, loaded by path: its name would clash with Python's own "site"
    spec = importlib.util.spec_from_file_location("icyus_site", ROOT / "tools" / "site.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.build_site(ROOT, version, tokens, everything, report)
    print("built Icyus %s: dist/icyus.css (%d KB), %d tokens, the site" % (version, len(css) // 1024, len(tokens)))


def release(version):
    if not re.match(r"^\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?$", version):
        sys.exit("icyus: a version is MAJOR.MINOR.PATCH, maybe with -label")
    changelog = (ROOT / "CHANGELOG.md").read_text()
    if not re.search(r"^## %s\s*$" % re.escape(version), changelog, re.M):
        sys.exit("icyus: CHANGELOG.md has no '## %s' section: write what changed first" % version)
    (ROOT / "VERSION").write_text(version + "\n")
    build()
    snap = ROOT / "site" / "v" / version
    if snap.exists():
        shutil.rmtree(snap)
    shutil.copytree(ROOT / "site", snap, ignore=shutil.ignore_patterns("v"))
    versions_path = ROOT / "site" / "versions.json"
    versions = json.loads(versions_path.read_text()) if versions_path.exists() else []
    if version not in [v["version"] for v in versions]:
        import datetime
        versions.insert(0, {"version": version, "date": datetime.date.today().isoformat(), "path": "v/%s/" % version})
    versions_path.write_text(json.dumps(versions, indent=1) + "\n")
    build()  # the pages again, with the new version in their list
    shutil.rmtree(snap)
    shutil.copytree(ROOT / "site", snap, ignore=shutil.ignore_patterns("v"))
    # inside a snapshot (site/v/X/), the other versions are two folders up
    page = snap / "versions.html"
    page.write_text(page.read_text().replace('href="v/', 'href="../../v/'))
    if (ROOT / ".git").exists():
        subprocess.run(["git", "-C", str(ROOT), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(ROOT), "commit", "-q", "-m", "Icyus " + version], check=False)
        subprocess.run(["git", "-C", str(ROOT), "tag", "-f", "v" + version], check=True)
    print("released %s: site/v/%s/, tag v%s" % (version, version, version))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["check"]:
        build(write=False)
    elif args[:1] == ["release"] and len(args) == 2:
        release(args[1])
    elif not args:
        build()
    else:
        sys.exit(__doc__)
