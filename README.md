# DayCommand intent models

On-device intent parser for the [DayCommand iOS app](https://cal.sadd.app/). The model maps a calendar command to one structured intent for the app to review and apply.

Weights ship as GGUF assets on [GitHub Releases](https://github.com/asjad-rehman/daycommand-models/releases). This repository holds the model card, checksums, provenance records and a public evaluation kit.

## Releases

| Release | Published | Base model | Method | Quantization | Asset |
| --- | --- | --- | --- | --- | --- |
| [v3](https://github.com/asjad-rehman/daycommand-models/releases/tag/v3) | 2026-08-31 | Qwen2.5-1.5B-Instruct | QLoRA fine-tune | Q4_K_M | `calendarai-intent-v3-q4_k_m.gguf`, 986,045,856 bytes |

v3 was trained for recurrence-v2 semantics and punctuation robustness.

## Download and verify

```bash
curl -LO https://github.com/asjad-rehman/daycommand-models/releases/download/v3/calendarai-intent-v3-q4_k_m.gguf
curl -LO https://raw.githubusercontent.com/asjad-rehman/daycommand-models/main/SHA256SUMS
sha256sum -c SHA256SUMS
```

On macOS, run `shasum -a 256 -c SHA256SUMS` for the last step. The expected SHA-256 is:

```text
6e454073647bc856eec1c2427c48caa5ce23ccab38afab0dac8d3f91f210c06b
```

It matches the digest GitHub records for the release asset.

## Model details

Read from the v3 GGUF header and tensor table:

| Property | Value |
| --- | --- |
| Architecture | `qwen2`: 28 blocks, hidden size 1,536, feed-forward size 8,960 |
| Attention | 12 query heads, 2 key-value heads (grouped-query) |
| Parameters | 1,543,714,304; the output layer shares the token embedding |
| Context length | 32,768 tokens; RoPE base 1,000,000 |
| Tokenizer | Byte-level BPE, 151,936-entry vocabulary, `qwen2` pre-tokenizer |
| Special tokens | EOS `<\|im_end\|>` (151645); BOS and padding `<\|endoftext\|>` (151643) |
| Quantization | Q4_K_M: 168 Q4_K tensors, 29 Q6_K tensors including the token embedding, 141 F32 tensors; 934.69 MiB of weights at 5.08 bits per weight |
| Chat template | Not embedded |
| License field | `apache-2.0`, linked to the upstream Qwen license; the same values as the upstream model card |

## Run with llama.cpp

The GGUF runs in [llama.cpp](https://github.com/ggml-org/llama.cpp) and tools built on it. Start a server, then send requests with temperature 0 for greedy decoding:

```bash
llama-server -m calendarai-intent-v3-q4_k_m.gguf -c 2048 --port 8080
```

```bash
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"temperature": 0, "messages": [
        {"role": "system", "content": "<your system prompt>"},
        {"role": "user", "content": "Move my 3pm meeting to tomorrow"}]}'
```

The fine-tune replies with a compact JSON object in DayCommand's intent schema, which this repository does not document. The app's prompt and grammar are private, so output from other prompts does not show the app's measured accuracy.

Prompt format:

- The file embeds no chat template, so llama.cpp falls back to generic ChatML (`<|im_start|>role\n…<|im_end|>\n`).
- Send a system message. With one, the fallback renders the same prompt as the upstream Qwen2.5 template. Without one, the Qwen2.5 template inserts a default system prompt that the fallback leaves out.
- No BOS token is prepended. That matches the upstream tokenizer, which sets `add_bos_token` to false.

Checked on 2026-12-10 with llama.cpp commit `f5e6915`, as vendored by llama-cpp-python 0.3.38, on four vCPUs of an Intel Xeon at 2.30 GHz:

- The SHA-256 matched and the model loaded.
- Tokenization matched the upstream Hugging Face tokenizer on 14 test strings, including special tokens, accented text, CJK and emoji.
- `llama-bench` measured 345 tokens/s prompt processing (pp512) and 24.5 tokens/s generation (tg128) on the CPU backend.
- llama.cpp warns that token 128247 (`</s>`) looks like a control token. The token comes from the upstream Qwen2.5 vocabulary.

## Intended use

Map one calendar command to a DayCommand intent inside the app, which reviews the intent before applying it.

Out of scope:

- Applying changes without review.
- General chat, question answering or tasks outside the calendar schema.
- Speech transcription and calendar-provider synchronization, which the app handles separately.

## Evaluation

| Record | Cases | Full matches | Rate | 95% interval (Wilson) |
| --- | ---: | ---: | ---: | --- |
| v3, internal held-out commands | 112 | 101 | 90.2% | 83.3%–94.4% |

A full match requires valid output with a matching action and fields. The harness and data behind this record are private, so it can't be reproduced from this repository. The interval covers sampling error on these 112 cases only. It doesn't cover new phrasings, locales or app versions. See the [engineering case study](https://github.com/asjad-rehman/engineering-portfolio/tree/main/case-studies/daycommand).

[EVALUATION.md](EVALUATION.md) defines a public protocol for independent synthetic benchmarks. [score.py](score.py) scores them with category breakdowns, error classes, confidence intervals and paired comparisons between model versions. It needs only Python 3.8 or later.

## Limitations

- Review output before applying it, especially for ambiguous event references, recurrence and relative dates.
- Accuracy depends on the app's prompt, grammar and date resolution, which the release doesn't include.
- The base weights went through two lossy quantizations: fine-tuning started from a 4-bit MLX checkpoint, and the release applies Q4_K_M on top. No measurement of the accuracy cost is published.
- The GGUF header lacks a chat template, an explicit BOS setting and the base-model revision. Its `general.name` is the placeholder `Fused`. [RELEASING.md](RELEASING.md) covers the fixes for the next release.

## Provenance

| Stage | Source | Revision and digest |
| --- | --- | --- |
| Upstream | [Qwen/Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) | Weights identical in every revision: `model.safetensors` SHA-256 `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee` |
| Starting checkpoint | [mlx-community/Qwen2.5-1.5B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit): 4-bit, group size 64, converted with mlx-lm 0.18.1 | `8b403126fc14f14cfc99bb4cfa72ecbc129ea677`; `model.safetensors` SHA-256 `0979f33d1bc58afcf696d13f57977644e7b11a6f0eec3e631d8e9463d18c0717` |
| Fine-tune | QLoRA on private DayCommand data, adapter fused | Not published |
| Release | GGUF conversion, Q4_K_M quantization | v3 SHA-256 above |

The recorded training configuration and the GGUF header (`general.base_model.0.repo_url`) both name the mlx-community checkpoint. That repository has one revision with weights, `8b40312`, uploaded 2024-09-18 and unchanged since. v3 therefore started from that revision.

## Licensing

Qwen2.5-1.5B-Instruct is Copyright 2024 Alibaba Cloud and licensed under Apache 2.0. [licenses/](licenses/Qwen2.5-1.5B-Instruct-LICENSE.txt) holds a verbatim copy of the upstream license, and [NOTICE](NOTICE) records attribution and the changes made for v3.

The v3 header's `general.license` field reads `apache-2.0`, matching the upstream model card. This repository grants no new license for the fine-tuned weights, the training data or other private materials. Anyone repackaging or redistributing the model should keep the upstream license and NOTICE with it, and state their own changes.

## Repository contents

| Path | Contents |
| --- | --- |
| [SHA256SUMS](SHA256SUMS) | Checksums for release assets |
| [EVALUATION.md](EVALUATION.md) | Public benchmark protocol and scoring rules |
| [score.py](score.py) | Standard-library scorer |
| [examples/](examples/gold.jsonl) | Fictional files that show the scorer's input format |
| [tests/](tests/test_score.py) | Scorer and repository checks; run `python3 -m unittest discover -s tests` |
| [RELEASING.md](RELEASING.md) | Checklist for publishing a model version |
| [NOTICE](NOTICE), [licenses/](licenses/Qwen2.5-1.5B-Instruct-LICENSE.txt) | Upstream attribution and license |
