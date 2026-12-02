# Rules for changing Icyus

- Edit the source (`tokens/`, `src/`, `tools/`), never `dist/` or `site/`: run `python3 tools/build.py` to rebuild them.
- The build must pass. If the contrast check fails, fix the colours; don't loosen the check.
- No forced colour: every accent-based colour must come from `--ic-seed`. Don't hard-code a hue in components.
- Motion is Icyus's own (springs, growing into place, ripples). Don't bring back the first Icyus's
  sliding marker or gliding content (`--nv-duration-travel` and `--nv-duration-expand` stay 0).
- Keep the `nv-` class names working: SchGlide and older pages use them.
- Write descriptions, docs and site text in plain, everyday words: say what a thing is and when to use it.
- A release (`tools/build.py release X.Y.Z`) needs a `## X.Y.Z` section in CHANGELOG.md first.
