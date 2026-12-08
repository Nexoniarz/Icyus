# Icyus

A design system that looks and moves like Material 3 Expressive, but isn't Material: its own
colours, shapes, motion and tokens. Pick one accent colour and Icyus makes every other colour from
it. Round shapes, springy motion, wide bold headings in Mona Sans, light, dark, high contrast and
OLED black.

## Use it

Copy `dist/` (the CSS, two scripts and the fonts folder) into your project:

```html
<link rel="stylesheet" href="icyus.css">
<script src="icyus.js" defer></script>   <!-- menus, pickers, tabs, dialogs, toasts -->
<script src="motion.js" defer></script>  <!-- the ripple, things arriving one by one -->
```

Your own accent: `:root { --ic-seed: #00796b; }`. Any colour works.

Modes follow the system. To force one, put these on `<html>`:
`data-theme="light|dark"`, `data-contrast="high|standard"`, `data-motion="productive"`.
For smaller controls put `data-density="compact"` on any element. For true black in dark mode
(OLED screens), add `data-black` to `<html>`. To move the second colour round the wheel, set
`--ic-turn` (degrees, default 165).

## What's in it

Every class starts with `ic-`.

| For | Use |
|---|---|
| Actions | `ic-button`, `ic-button-group`, `ic-chip` |
| Boxes | `ic-card`, `ic-surface`, `ic-stat-group`, `ic-skeleton` |
| Typing and choosing | `ic-input`, `ic-field`, `ic-picker`, `ic-switch`, `ic-checkbox`, `ic-radio`, `ic-slider` |
| Date and time | `ic-calendar`, `ic-timepicker` |
| Getting around | `ic-nav`, `ic-nav-tabs`, `ic-menu`, `ic-steps`, `ic-scroller` |
| Messages | `ic-dialog`, `ic-tooltip`, `ic-progress`, `ic-badge`, `ic.toast()` |

The [components page](https://nexoniarz.github.io/Icyus/components.html) shows them working.

## From a script

`icyus.js` sets up what's on the page when it loads. After that:

```js
ic.toast("File deleted", { action: "Undo", onAction: restore });
ic.setTheme("dark");          // "light", "dark" or "system"
ic.openDialog("my-dialog");   // an element or its id
ic.wire(newContent);          // after adding markup to the page
```

Choosing something sends an event: `ic:date`, `ic:time`, `ic:select`, `ic:theme`.

## Coming from 2.0

3.0 renamed every `nv-` name to `ic-`: classes, `data-` settings, events and the script object.
The old names don't work any more. Replace `nv-` with `ic-`, `data-nv-` with `data-ic-`, `nv:` with
`ic:` and `nv.` with `ic.`. For the old `--nv-` variables use the tokens, for example
`--ic-space-4` or `--ic-color-primary`. See [CHANGELOG.md](CHANGELOG.md) for what was removed.

## Build it

You need Python 3, nothing else.

```sh
python3 tools/build.py            # tokens -> dist/ and site/, with the contrast checks
python3 tools/build.py check      # only the checks
python3 tools/build.py release 3.1.0   # needs a "## 3.1.0" section in CHANGELOG.md first
```

Open `site/index.html` to see the documentation, or the published site at
https://nexoniarz.github.io/Icyus/ (updated by .github/workflows/pages.yml on every push to main).

## What's where

- `tokens/` – the source: every colour, size, font, corner and spring, in the DTCG format.
- `src/components/` – the component styles; `src/icyus.js` and `src/motion.js` – the scripts.
- `tools/build.py` – turns the tokens into `dist/` and checks them; `tools/site.py` – the site.
- `dist/` and `site/` – built, don't edit by hand.

See [GUIDELINES.md](GUIDELINES.md) for how to design with it, and [AGENTS.md](AGENTS.md) for rules when changing it.

## Licences

Icyus is Apache 2.0 (see LICENSE). Mona Sans and Mona Sans Mono are under the SIL Open Font
License (fonts/OFL-MonaSans.txt) and are included unchanged.
