# Prompts for this lesson's pictures

Made with Figma's `generate_image` (file *Course lesson art*) at 1536 x 1024, then
`cwebp -q 80 -resize 1200 800`.

The LLM track's world, from llm-basics: the old storyteller at his desk at the foot of the round
library tower, the small explorer in a green hooded cloak, plain glowing tiles for tokens, a
blank standing card for the instructions. New here: a small copper still on the desk, tended by
the storyteller, that boils a heap of old tiles down to a few (the summary, one more model
call, and lossy: the vapour is the detail that goes), and a small tin the explorer carries
between visits (the memory file). The storyteller keeps nothing: what's on the desk came with
the explorer. Prompt caching has no picture, on purpose: every image tried made the storyteller
look as if he remembered.

## `the-old-story-boiled-down.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (first try):

> A whimsical, painterly editorial illustration at the foot of an enormous round library tower at dusk, closed books on the curving shelves fading up into blue-violet shadow, seen close, at desk height. An old storyteller in a deep blue robe sits at his long wooden desk under one warm hanging lamp. In the middle of the desk stands a small round copper still with a curved spout, warmed by a single candle; the storyteller tends it, one hand resting on its side. A tiny explorer in a green hooded cloak, lantern set down on the desk, stands on a wooden stool and tips a great heap of old, dim teal and amber square tiles from a shallow wooden scoop into the still's open top: the long early part of the story, gathered up from the desk. Under the spout sits exactly one little dish, and in it lie only a few small tiles, glowing softly: a handful in place of the whole heap. Thin wisps of teal and amber vapour rise from the still and fade into the dark above, the detail that does not survive. At the far end of the desk one small folded card of plain cream paper stands up like a tent, completely blank and untouched. Right in front of the storyteller a short row of a few bright teal and amber tiles, the newest, lies whole and untouched. Between the card and that short row, a wide stretch of bare wood has been cleared, with room to spare. All books have blank covers and blank spines; the card is blank; every tile is plain and smooth, with no marks, symbols or writing on it. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `what-you-built.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (first try; as drawn, the tiles from the tin glow amber and the storyteller picks up
  the first of them, so the lesson's alt text says he reads them):

> A whimsical, painterly editorial illustration of the same old storyteller in a deep blue robe at his long wooden desk at the foot of an enormous round library tower, on a new evening, seen from the side at floor level; beyond the desk the tower's tall arched doorway stands open to a dusk sky, and closed books spiral up the curving shelves into blue-violet shadow. The desk is almost bare, clean and calm, with a long stretch of empty wood. A tiny explorer in a green hooded cloak has just come in through the doorway, lantern still in one hand, and has set a small open tin box on the desk: the tin is empty now, because the few small softly glowing square tiles it carried have just been laid in a short neat row beside one small folded card of plain cream paper that stands up like a tent, completely blank. Next to them lies a short row of teal tiles, the explorer's greeting. The storyteller leans forward with a warm smile of welcome, looking down at the few tiles from the tin, and sets down the first amber tile of his reply. At the far end of the desk a small round copper still with a curved spout stands cold and quiet, its candle unlit, waiting until it is needed. There is nothing else on the desk: everything on it came in with the explorer. All books have blank covers and blank spines; the card and the tin are blank; every tile is plain and smooth, with no marks, symbols or writing on it. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.
