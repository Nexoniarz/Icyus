# Changelog

All notable changes to Icyus. Versions follow semantic versioning: the first number goes up when a
change could break your work, the second for new things, the third for fixes.

## 2.0.0-alpha.1

The first look at Icyus 2, a new design system that replaces the first Icyus.

- Built on Material 3 Expressive: colour roles, round shapes, springy motion, corners that change when pressed.
- Any accent colour: set `--ic-seed` and every colour follows, live. Blue is only the default.
- The colour opposite the accent marks "you are here": the focus ring, the current step, progress.
- Chosen things get one sharper corner on the reading side ("drift").
- New motion: things grow into place with springs, presses ripple, indicators grow from where you start reading.
  The first Icyus's sliding and gliding is gone.
- Mona Sans with wide, bold headings.
- Tokens in the DTCG format, built into CSS, JSON and Lua. The build checks text contrast in four colour modes with 24 accents.
- Light, dark and high-contrast modes, plain motion, and a compact size.
- Keeps the first Icyus's `nv-` class names, so existing pages keep working.
- A documentation site with a page per version.
