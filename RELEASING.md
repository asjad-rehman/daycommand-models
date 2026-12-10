# Releasing a model version

Follow this checklist for every new version. v3 predates it; the [README](README.md#limitations) lists where v3 falls short.

## Build

1. Pin the base model by repository and revision in the training configuration.
2. Quantize once. Train against, or fuse the adapter into, full-precision base weights, for example [Qwen/Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) at revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Then convert to GGUF and quantize, and confirm the change with the paired comparison under Verify. v3 started from a 4-bit checkpoint, so its base weights went through two quantizations.
3. Build Q4_K_M and at least one larger type, such as Q5_K_M or Q8_0. Record each file's size and its paired benchmark result before choosing which to ship.

## Header metadata

Convert with a current `convert_hf_to_gguf.py` from llama.cpp. Before converting, check that the fused model directory has the base model's tokenizer files, including its chat template in `tokenizer_config.json` or `chat_template.jinja`. Pass identity metadata with `--metadata overrides.json`:

```json
{
  "general.name": "DayCommand Intent",
  "general.version": "v4",
  "general.base_models": [
    {
      "name": "Qwen2.5 1.5B Instruct",
      "organization": "Qwen",
      "repo_url": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
    }
  ]
}
```

Then dump the header with `gguf-dump --no-tensors`, from the `gguf` Python package, and confirm:

| Key | Expected value |
| --- | --- |
| `general.name`, `general.version` | Product name and release tag, not a placeholder such as `Fused` |
| `general.base_model.0.repo_url` | Base repository at the pinned revision |
| `tokenizer.chat_template` | The template that formatted the training data |
| `tokenizer.ggml.add_bos_token` | `false`, as in the upstream tokenizer |
| `general.license` | The license chosen for the fine-tuned weights. The converter reads it from the `license` field of the model card (`README.md`) in the model directory; the override file can't set it. |

`gguf-new-metadata` from the same package can rewrite the name, description and chat template of an existing file without touching its weights, for example `gguf-new-metadata --general-name "DayCommand Intent" --chat-template-config tokenizer_config.json in.gguf out.gguf`. It can't add `add_bos_token`, so set that at conversion. Embedding a template changes how prompts without a system message render, so embed only the one used in training.

## Verify

1. Compute the SHA-256 and add the line to [SHA256SUMS](SHA256SUMS).
2. Load the file in llama.cpp. Compare its tokenization with the upstream tokenizer, and run greedy generation on a few fictional commands.
3. Run the internal benchmark with the app's prompt and grammar. Record cases, full matches, the 95% interval and category scores. Score the previous release on the same cases and compare with `score.py --baseline`.

## Publish

1. Use a new tag for every new file. Never replace an asset under an existing tag, since its published digest must stay valid.
2. Attach [NOTICE](NOTICE) and the [upstream license](licenses/Qwen2.5-1.5B-Instruct-LICENSE.txt) to the release, and put the SHA-256 in the release notes.
3. Update the README's release table, model details, evaluation record and provenance.
