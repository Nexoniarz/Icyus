# Designing with Icyus

## Colour

- Pick one accent. Don't add other brand colours on top: use the roles (`--ic-color-primary`,
  `--ic-color-secondary-container`, ...) and they'll fit any accent and every mode.
- Always put "on" colours on their background: `on-primary` text on `primary`, and so on.
- The opposite colour (`signal`, `tertiary`) means "you are here": focus, the current step,
  progress. Don't use it for decoration, or it stops meaning anything.
- The fade from accent to opposite colour (`--ic-color-gradient-dawn`) is for one thing per screen at
  most: a hero, a progress bar, the line under the current tab.
- Red is for errors and deleting, green for things that worked. Never for anything else.

## Shape

- Small things get small corners, big things big ones: chips 8, fields 12, cards 18, dialogs 28.
- Buttons are pills.
- When something is chosen, sharpen its top corner on the reading side (`--ic-shape-drift`).
  Only for chosen things.

## Motion

- Use the springs: `fast` for small things, `default` for most, `slow` for big moves.
- Things appear by growing from slightly smaller, not by sliding in from the side.
- Colour and fades use `--ic-duration-quick` with `--ic-easing-effects`, not a spring.
- Everything must still work with `data-motion="productive"` and with reduced motion.

## Type

- One `display` line per page at most. Headings are wide and bold; reading text isn't.
- Use the `ic-` text style classes (or the `--ic-type-*` tokens), not your own sizes.

## Messages

- A toast is for news that can be missed: "Saved", "Moved to the bin". Offer Undo instead of
  asking "are you sure?" when the action can be taken back.
- A dialog is for things that must be answered before going on.
- A tooltip is a short extra hint. Never put something people need only in a tooltip.
- A skeleton holds the place of content that is loading; use a progress bar when you know how far along it is.

## Surfaces

- Flat: tell boxes apart with the container colours and the thin rim. Shadows only for things
  that float (menus, dialogs).
- No glass or blur.
