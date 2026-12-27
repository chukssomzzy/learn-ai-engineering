# Prompts for this lesson's pictures

Made with Figma's `generate_image` (file *Course lesson art*) at 1536 x 1024, then
`cwebp -q 80 -resize 1200 800`.

These pictures use the LLM track's world from llm-basics: the old storyteller at his desk at
the foot of the round library tower, the small explorer in a green hooded cloak, plain glowing
tiles. New here: the storyteller can only lay tiles, so a tool call is a shallow brass dish of
tiles set out in place of an answer, and the result goes back into the same dish. The tools
belong to the explorer, on a small handcart: a spyglass with a teal ribbon (a tool that looks
something up) and a lamplighter's pole with a coral ribbon (a tool that changes something). A
tile in the dish matches a ribbon: that is the tool's name. A cracked grey tile is an error, as
in llm-first-call.

## `the-storyteller-asks.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-26
- Prompt:

> A whimsical, painterly editorial illustration inside the foot of an enormous round library tower at dusk, closed books on curving shelves rising into blue-violet shadow. On the left, deep inside, an old storyteller in a deep blue robe sits in his chair at a long wooden desk under one warm hanging lamp, both hands folded on the desk, waiting. On the desk lies a short row of small, smooth, pale amber glowing square tiles, the question he was brought. After the row, pushed to the end of the desk nearest the doorway, sits one shallow round brass dish holding exactly two tiles: one bright teal tile and one small cream tile beside it; the rest of the dish is empty, with clear room left in it, and the desk beyond the dish is bare. On the right, the tower's tall arched doorway stands open to the evening: dark hills and one bright star low in the sky. On the threshold, a few steps from the dish, stands a small explorer in a green hooded cloak, a lantern at their feet, looking out through a brass spyglass raised to the star. A long ribbon of the same bright teal as the tile in the dish is tied around the spyglass and trails from it. Beside the explorer stands their own small wooden handcart, far out of the storyteller's reach, carrying a few other brass tools, among them a long lamplighter's pole with a long coral ribbon. The storyteller has not left his chair and holds no tool. There are only two figures in the picture. All books have blank covers and blank spines; every tile is plain and smooth, with no marks, symbols or writing. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `what-you-built.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (second try; in the first, every dish held a grey tile, so the one cracked tile didn't
  stand out, and the answer row ran beside the dishes, not after them):

> A whimsical, painterly editorial illustration of the same old storyteller in a deep blue robe at his long wooden desk at the foot of an enormous round library tower at night, closed books on curving shelves rising into blue-violet shadow, seen from the side and close to the desk, under one warm hanging lamp. Along the desk, after a short row of pale amber glowing square tiles, stand exactly three shallow round brass dishes in a line, one after another. Each dish holds one small coloured tile that was first set in it, teal or coral, and beside it one more tile that a small explorer brought back and placed there. In two of the dishes that returned tile glows bright gold; in exactly one dish the returned tile is broken: cracked right across, dark and dull grey, with no glow at all, the only grey tile in the picture. Beyond the last dish, at the far end of the desk, the storyteller is laying down the final tile of a short row of warm amber tiles: his answer, finished at last. At the near edge of the desk stands the small explorer in a green hooded cloak, a lantern in one hand. Behind them the tower's tall arched doorway stands open to the night, and just outside it a line of small lanterns hangs from a rope between two posts: exactly one lantern is lit, glowing coral, and all the others are dark. Beside the doorway stands the explorer's small wooden handcart with its tools put back: a brass spyglass with a long teal ribbon and a long lamplighter's pole with a long coral ribbon. The storyteller holds no tool. There are only two figures in the picture. All books have blank covers and blank spines; every tile is plain and smooth, with no marks, symbols or writing. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.
