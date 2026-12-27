# Prompts for this lesson's pictures

Made with Figma's `generate_image` (file *Course lesson art*) at 1536 x 1024, then
`cwebp -q 80 -resize 1200 800`.

The model is the deep-blue book from *Open models: Hugging Face and Ollama*, in the explorer's
hut. No training happens in this lesson, so the book stays closed in all three pictures. One
training example is a "two-tile piece": one teal tile (the question) joined to one amber tile
(the answer), the colours of *How LLMs work, for builders*. The patched sack tipped out on a
cloth is the raw data; the wooden box is the training set; the small tray is the validation
set; the locked iron-bound chest in a niche in the wall is the held-out test set, which shines
coral when a piece outside it has a twin inside; the blank cream paper label is the data card
(not the coral ribbon tag of the open-models pictures, which is the licence). The chest stands
for the held-out set in the fine-tuning lessons that follow.

## `few-clean-from-many.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt:

> A whimsical, painterly editorial illustration of the grass in front of a small round stone hut with a thatched roof at dusk, with a lantern hanging beside its open wooden door. On the grass a wide plain cloth is spread, and a big patched sack has been tipped out onto it: a great untidy drift of small two-tile pieces spills across the cloth, a heap far bigger than the explorer. Each piece is a little bar made of one teal square tile and one amber square tile joined side by side. Many pieces in the drift glow softly, but a great many are spoiled and dull: some caked in dark mud, some cracked or broken in half, some tangled in grey cobweb, and some stuck fast together in little stacks of copies. A tiny explorer in a green hooded cloak kneels at the edge of the drift with a lantern, holding one clean glowing piece up to the light to look at it closely. Beside the explorer stands exactly one small open wooden box, and in it a few short neat rows of clean, brightly glowing pieces stand upright, all turned the same way: far fewer than in the drift. Behind the explorer, on the bare grass, lies a dull grey pile of spoiled pieces already thrown out. Through the hut's open door, in the warm light inside, exactly one very large closed book bound in plain deep blue cloth lies on a table, its page edges glowing a soft amber: closed, waiting. Every tile is plain and smooth, with no dots, marks, symbols or writing on it; the book's cover is blank. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `a-twin-in-the-chest.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt:

> A whimsical, painterly editorial illustration inside a small round stone hut at night, snug and warm, lit by a hearth fire and one lantern. In a deep arched niche in the stone wall, set apart from everything else in the room, sits exactly one small iron-bound wooden chest, its lid shut tight and locked with one brass padlock. On a low wooden stool just in front of the niche stands one open wooden box filled with neat rows of small two-tile pieces, each a little bar made of one teal square tile and one amber square tile joined side by side, all glowing softly teal and amber. Exactly one piece in the box has lit up a bright coral, quite unlike all the others, and at the same moment the same bright coral light shines out of the locked chest through its keyhole and the seam of its closed lid: the piece in the box has a twin locked inside the chest. A tiny explorer in a green hooded cloak stands by the stool, lifting that one coral piece out of the box with both hands and looking up at the glowing keyhole. The chest stays shut; nothing is taken out of it. In the background, on a table, lies one very large closed book bound in plain deep blue cloth, its page edges glowing a soft amber, waiting. Every tile is plain and smooth, with no dots, marks, symbols or writing on it; the book's cover is blank and the chest has no markings. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `what-you-built.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (the words "with its hinged lid thrown back" were added after the first two pictures
  drew the box with a hinged lid, so the three match):

> A whimsical, painterly editorial illustration inside the same small round stone hut at dusk, seen from the back of the room looking out through its open wooden door. On a sturdy wooden table in the foreground lies exactly one very large closed book bound in plain deep blue cloth, its page edges glowing a soft amber: still closed, waiting. Beside the book stands one long open wooden box with its hinged lid thrown back, full from end to end with neat straight rows of small two-tile pieces, each a little bar made of one teal square tile and one amber square tile joined side by side, every piece clean, glowing and turned the same way. Next to the long box is one small shallow wooden tray holding a much smaller handful of the same pieces in a single short row. A tiny explorer in a green hooded cloak stands on a wooden chair at the table, tying one large blank cream paper label on a plain string to the long box. Away from the table, in a deep arched niche in the stone wall, sits exactly one small iron-bound wooden chest, shut and locked with a brass padlock, dark and quiet, with no light coming from it. Through the open door, out on the grass in the blue dusk, a wide cloth lies spread with a large dull grey heap of spoiled, broken pieces left behind on it, and an empty patched sack beside it. Far away across the valley, tiny on the horizon, rises an enormous round library tower with one small glowing doorway. The label is blank, the book's cover is blank, and every tile is plain and smooth, with no dots, marks, symbols or writing. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.
