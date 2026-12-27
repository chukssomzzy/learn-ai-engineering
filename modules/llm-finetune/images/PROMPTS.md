# Prompts for this lesson's pictures

Made with Figma's `generate_image` (file *Course lesson art*) at 1536 x 1024, then
`cwebp -q 80 -resize 1200 800`.

The model is the great blue book from *Open models: Hugging Face and Ollama*, open at the
same painted hills: the painting is its weights. The LoRA adapter is a thin clear leaf laid
over the page, with a coral lantern path painted on it: what you see is the page plus the
leaf, and the page itself is never repainted. The free GPU notebook is a workshop on a
flat-topped cloud, moored to the hillside for the night and gone at first light; the logbook
is the results record you bring down from it. In the closing picture, the iron-bound chest
with its padlock open is the held-out questions, the chest that *Fine-tuning vs RAG, and the
data* keeps locked in a niche in the hut wall, and the pointer board ringed with eight stones
is the classifier, one stone for each lesson.

## `a-leaf-over-the-page.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (the picture drew the corners of two more leaves at the book's lower right, not a
  few along its edge, and a faint line where the path will go on past the brush):

> A whimsical, painterly editorial illustration, a close view of a sturdy wooden table inside a small round stone hut at dusk, lit by one warm lantern. On the table lies exactly one very large open book bound in plain deep blue cloth, its page edges glowing a soft amber. A simple landscape is painted right across its two open pages: rolling blue-violet hills under a sunset sky with one round sun. The book's own paint is old and long dry. Over the right-hand page only lies one thin, clear, glassy leaf, like a sheet of fine mica; its edges catch the lantern light, so it is plainly a separate sheet lying on top of the page. A tiny explorer in a green hooded cloak stands on a wooden stool beside the book and, with one fine brush, is painting on the clear leaf, and only on the leaf: a narrow winding path in bright coral crossing the hills, with a few tiny unlit lanterns along it. The paint is wet and shining, and the path is only half finished: the far part of the leaf is still clear. The path stops exactly at the edge of the leaf: on the left-hand page, which has no leaf over it, the same hills have no path at all. Beside the book stands one small open pot of coral paint. On the floor behind the table a big wooden paint chest stands shut, its lid strapped down. A few more thin clear leaves, their edges tinted coral, stick out a little from between the book's later pages. The book's cover is blank and its pages hold only the painting, with no writing. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `a-borrowed-cloud.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (the picture drew the mooring rope still tied to its post, with its far end loose in
  the air, and a wooden ladder, not a rope one):

> A whimsical, painterly editorial illustration of a grassy hillside at first light, the sky deep blue-violet above and warming to amber and coral along the horizon. Low over the hillside floats one broad, flat-topped cloud, soft and solid as a raft, and on top of it stands a small open-sided wooden workshop: a canvas awning on four posts, one hanging lamp still lit, and under it a great workbench. On the workbench lies exactly one enormous open book bound in plain deep blue cloth, as long as a rowing boat, its pages glowing soft amber, with one thin clear leaf lying over one of its pages. The cloud is leaving: it has begun to lift and drift away to the right, its mooring rope has slipped off a wooden post in the grass and trails loose through the air, and the foot of a rope ladder hanging from the cloud's edge now swings a little above the grass. Nobody is on the cloud. On the grass below, safely down, stands a tiny explorer in a green hooded cloak, a lantern at their feet, hugging one closed logbook against their chest with both arms and looking up at the cloud as it goes. Far off, up the hill, a small round stone hut with a thatched roof shows one warm lit window: home. The book's cover and the logbook's cover are plain and blank. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.

## `what-you-built.webp`

- Model: `gpt-image-2.5-flare`
- Date: 2026-12-27
- Prompt (the second try. The first had a plain wooden box for the held-out questions, which
  is the training set's box in *Fine-tuning vs RAG, and the data*, and a ring of twelve grey
  stones that read as a clock face; this one has the chest and eight stones. Both tries drew
  the far cloud's workshop as a small lit house, not the awning of `a-borrowed-cloud.webp`,
  and this one drew a pale river on the left-hand page):

> A whimsical, painterly editorial illustration inside a small round stone hut at dawn, snug and warm, a low hearth fire glowing. In the middle stands a sturdy wooden table, and on it lies exactly one very large open book bound in plain deep blue cloth, its page edges glowing soft amber, with a simple landscape painted right across its two open pages: rolling blue-violet hills under a sunset sky with one round sun. A tiny explorer in a green hooded cloak stands on a wooden stool at the table and holds up one thin clear glassy leaf by its edge, lifted off the right-hand page like a page half turned. Painted on the clear leaf is a finished winding path in bright coral with a few tiny lanterns along it, every lantern glowing warm amber, so the glowing path hangs in the air on the leaf; on the page beneath it the hills are bare, with no path, exactly as they always were. The explorer looks from the leaf to the page, comparing the two. On the table in front of the book stands a small iron-bound wooden chest, its brass padlock hanging open and its lid raised, holding a short row of small, smooth, teal glowing square tiles. Near it lies a small round wooden board with one brass pointer at its centre and a ring of eight small smooth stones around its rim, each stone a different soft colour, the pointer resting on one stone. A closed logbook with a blank cover lies at the corner of the table, and the explorer's lantern stands beside it. Through the hut's one round window, far away in the dawn sky over the valley, one small flat-topped cloud with a tiny lit workshop on it drifts away. The book's cover is blank and its pages hold only the painting; every tile and stone is plain and smooth, with no marks on it. No screens, no markings anywhere. A painterly storybook editorial illustration, gouache and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet, soft light, calm, with room to breathe. No text, no letters, no numbers, no logos.
