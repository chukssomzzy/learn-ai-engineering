# Prompts for this lesson's pictures

Made with Figma's `generate_image` (file *Course lesson art*) at 1536 x 1024, then
`cwebp -q 80 -resize 1200 800`.

Until now the model was the storyteller in the far library tower. In this lesson it becomes a
file you can hold, so here it is a book: one large book bound in deep blue cloth, the blue of
the storyteller's robe, that the explorer takes home from a public stall and that answers in
tiles when it is open. The handcart is Ollama, which fetches the book and keeps it. The same
book comes in three editions, the three quantised files: the same pages, each painted with
fewer shades. Teal tiles are the question and amber tiles the reply, as in *How LLMs work, for
builders*.

## `a-book-to-take-home.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt:

> A whimsical, painterly editorial illustration of a grassy hillside at dusk. A narrow path winds up the hill to a small round stone hut with a thatched roof, one warm lit window and a thread of chimney smoke, near the top of the picture: the explorer's own home. On the path, climbing toward the hut, a tiny explorer in a green hooded cloak holds a lantern and pulls one small wooden handcart. Lying on the handcart is exactly one very large closed book, bound in plain deep blue cloth, almost as big as the explorer; its page edges glow a soft warm amber that lights the cart and the grass around, and one small blank coral ribbon tag hangs from its spine. Far behind them, small on the horizon across a wide valley, rises an enormous round library tower with one tiny arched doorway glowing at its foot. Down in the valley where the path begins, small and far away, stands an open-air wooden book stall under a hanging lantern, its shelves holding many more closed books for travellers to take a copy of. The explorer is walking away from the tower, toward home. The book's cover and spine are completely blank, and there are no signs. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `the-same-picture-coarser.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt:

> A whimsical, painterly editorial illustration, a close view from just above a long wooden table lit by one warm lantern in the evening. Exactly three open books lie side by side in a row, from the largest on the left to the smallest on the right: a great heavy tome, a middle-sized book, and a small pocket book. All three are bound in the same plain deep blue cloth, and all three are equally thick, with the same number of pages: only their height and width differ. Each of the three books lies open at the same picture, painted right across its two open pages: a simple landscape of rolling hills under a sunset sky with one round sun. In the great tome the picture is painted in countless softly blended shades, the sky one smooth glow from amber through coral into blue-violet. In the middle book the same picture looks almost exactly as smooth. In the small pocket book the same picture is painted with only a few flat colours: its sky is a few broad flat bands of colour with clear hard edges, and its hills are plain flat shapes, yet it is plainly the same landscape, with nothing missing. Beside the great tome stands a big wooden paint chest crowded with a great many small jars of paint in every shade; beside the pocket book lies one tiny tin holding only a few pans of paint. A tiny explorer in a green hooded cloak stands on a wooden stool at the right end of the table, one hand on the small pocket book, looking closely at its picture. The open pages hold only the painting, with no writing, and the covers are blank. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `what-you-built.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (the second try; the first, without the words about the columns' height, drew six,
  five and four amber tiles, tallest over the biggest book, which wrongly suggests the biggest
  file writes most):

> A whimsical, painterly editorial illustration inside a small round stone hut at night, snug and warm, lit by a hearth fire and one lantern. In the middle stands a sturdy wooden table, and on it lie exactly three open books side by side in a row, from the largest to the smallest: a great heavy tome, a middle-sized book, and a small pocket book, all bound in the same plain deep blue cloth, each with one small blank coral ribbon tag, their open pages glowing soft amber. On the table in front of each book lies the same short row of small, smooth, teal glowing square tiles: the same question, set before each book. From the open pages of each of the three books a column of small, smooth, amber glowing square tiles rises into the air, one tile above another; the three columns are exactly the same height, with the same number of tiles in each: each book is answering. A tiny explorer in a green hooded cloak stands on a wooden stool at the end of the table, lantern raised, looking along the row of books and comparing the three answers. By the hut's wooden door, which is shut, the small wooden handcart stands empty. Through the hut's one small round window, far away across a dark valley under the stars, stands an enormous round library tower with one tiny arched doorway glowing at its foot. The books' covers are blank and their pages hold no writing; every tile is plain and smooth, with no marks, symbols or writing on it. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.
