# Designing for a 48 pixel strip

The Nexus sits at the bottom of your field of view and gets glanced at for a second or two.
The default theme and the widgets follow from that:

- **One thing leads each page.** Five or six cards at most. Detail is a tap away, never on the
  front.
- **Cards on a dark surface.** Each element is on its own rounded card with a small gap. This
  separates things without lines, and stays calm next to a lit keyboard.
- **Numbers in a condensed face.** Large values fit narrow cards. Units are smaller and grey,
  so the number reads first.
- **State is a dot, not a coloured number.** Text stays in text inks, and a status shows as a
  green, amber or red dot in the corner. Colour is never the only signal, and a row of numbers
  does not turn into a traffic light.
- **A tap mark says a tap opens something.** A small accent dot in a card's top-right
  corner, or the header's when the whole tab is tappable. Nothing without one reacts to a tap,
  so you never have to guess.
- **Status colours mean state and nothing else.** The accent is for identity (headers,
  ordinary meters). Good, warn and bad appear only when something is good, needs a look, or is
  wrong.
- **Meters are thin.** A 3 px bar on a dark track of its own hue: the accent, then warn from
  75%, then bad from 90%.
- **Stale is visible.** Old or missing data greys out or says so, and is never shown as
  current.
- **Alerts are a tinted card**, with a coloured stripe and badge, not a block of red.

All of these are defaults. The [Theme](../reference/theme.md) changes any of them.
