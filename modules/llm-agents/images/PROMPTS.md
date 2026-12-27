# Prompts for this lesson's pictures

Made with Figma's `generate_image` (file *Course lesson art*) at 1536 x 1024, then
`cwebp -q 80 -resize 1200 800`.

The LLM track's world, from llm-basics, llm-rag and llm-tool-calling: the old storyteller at his
desk at the foot of the round library tower, the small explorer in a green hooded cloak, the
barn-owl librarian who fetches books (the search), and the shallow brass dish in which the
storyteller sets out a request, since he can only ask. New here: each flight of the owl leaves a
trail of light that goes out from the desk and comes back to it, so the agent's loop is a loop
you can see, and the trails that stay hanging are the trace. A short row of candles beside the
explorer is the step limit, put out one by one. A small brass hand bell on the desk is
`final_answer`. The storyteller never points at a shelf: he chooses what to look for, and the
search finds where it is. A stuck run has no picture, on purpose: a repeated call is never run,
so the owl must not be shown flying the same loop twice.

## `the-owl-goes-up-again.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt:

> A whimsical, painterly editorial illustration at the foot of an enormous round library tower at dusk, seen from a few steps back so that the curving shelves of closed books rise high above a long wooden desk into blue-violet shadow. An old storyteller in a deep blue robe sits in his chair at the desk under one warm hanging lamp. Exactly two books lie open in front of him, softly glowing: what a barn owl has already fetched for him. He has looked up from them and has just set one small teal tile in a shallow brass dish at the edge of the desk, his request for something more; one hand still rests on the rim of the dish. At the near end of the desk a tiny explorer in a green hooded cloak stands on a wooden stool with one arm raised: the barn owl librarian has just lifted off from that arm and is climbing into the tower again, trailing a fresh ribbon of golden light behind it. Exactly two older ribbons of golden light still hang in the air from the owl's two earlier flights, like the trails of a sparkler: each one rises from the desk in a wide curve, touches a shelf, and curves back down to the desk. They are two separate loops of different sizes, one reaching high up to the left, the other lower and to the right. On the desk beside the explorer stands a short row of small candles in a brass holder: a few have already been put out, a thin thread of smoke rising from the latest, and the rest still burn. The explorer's lantern stands on the floor by the stool. The storyteller stays in his chair and holds no book and no tool. There are only two people and only one owl in the picture. All books have blank covers, blank spines and blank pages, and the tile is plain and smooth, no writing anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `what-you-built.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (the first try, kept: its amber trail is a full loop, its teal and coral trails go out
  to their shelves without coming back, and it drew two small bells. A second try that asked
  for three closed loops "shaped like a tall petal" with "both ends of every loop" on the desk
  drew them, but left the storyteller out, with the owl on a robe-draped chair in his place):

> A whimsical, painterly editorial illustration of the same old storyteller in a deep blue robe at his long wooden desk at the foot of an enormous round library tower, late at night, seen from further back and low down, so the whole height of the curving shelves of closed books rises above the desk into blue-violet shadow. Above the desk hang exactly three great loops of light, each in its own colour: one amber, one teal and one coral. Each loop rises from the desk, touches a shelf and curves back down to the desk: they are the paths a barn owl flew on three different evenings, for the same question. The amber loop and the teal loop climb by different routes, one wide and one narrow, and both touch the same shelf high on the left, where one single book glows bright gold. The coral loop goes the other way, to a shelf on the right where no book glows. On the desk in front of the storyteller stand a small brass hand bell and a short row of small candles in a brass holder, a few put out and the rest still burning. The barn owl librarian rests on the back of his chair, its work done. In the foreground a tiny explorer in a green hooded cloak stands on the stone floor, half turned away from us, holding a lantern up and looking up at the three loops, comparing them. There are only two people and only one owl in the picture. All books have blank covers and blank spines, no writing anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.
