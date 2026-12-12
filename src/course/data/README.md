# Course data files

## `smollm2-135m-tokenizer.json`

The tokenizer of SmolLM2-135M, the small open model the course fine-tunes in module 43. Module 25
counts tokens with it, through `course.tokenizer.load_tokenizer()`, with no network access.

- Source: <https://huggingface.co/HuggingFaceTB/SmolLM2-135M/blob/93efa2f097d58c2a74874c7e644dbc9b0cee75a2/tokenizer.json>
- Revision: `93efa2f097d58c2a74874c7e644dbc9b0cee75a2` (the model repo's commit, last modified 2025-02-06)
- SHA-256: `9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c`
- Licence: Apache License 2.0, as the model card states (<https://huggingface.co/HuggingFaceTB/SmolLM2-135M>).
  Copyright Hugging Face. Unchanged from the source.
- Downloaded: 2026-12-11.

Its counts match SmolLM2's, not those of any hosted model: other providers' tokenizers split text
differently, so a provider's `usage` numbers will differ a little.
