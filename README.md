# DayCommand model artifacts

This repository distributes a versioned GGUF intent parser used by the [DayCommand iOS app](https://cal.sadd.app/). It maps calendar commands to structured intents for the application to review and apply.

| Release | Model | Quantization |
| --- | --- | --- |
| [v3](https://github.com/asjad-rehman/daycommand-models/releases/tag/v3) | Qwen2.5-1.5B QLoRA fine-tune | Q4_K_M GGUF |

Download the asset from the versioned release and compare its SHA-256 digest to the published value:

```text
6e454073647bc856eec1c2427c48caa5ce23ccab38afab0dac8d3f91f210c06b
```

Use `shasum -a 256 calendarai-intent-v3-q4_k_m.gguf` on macOS or `sha256sum calendarai-intent-v3-q4_k_m.gguf` on Linux.

## Intended use and limitations

The parser is tuned for DayCommand’s calendar schema. Review output before applying changes, especially for ambiguous event references, recurrence, and relative dates. Behavior depends on the application prompt, grammar, and downstream calendar resolution.

The internal v3 evaluation counted 101 full matches in 112 held-out full-command cases. A full match requires valid output and matching action and fields. The release makes the model available for inspection. Reproducing the published score requires the original application harness and evaluation data, which are private. See the [engineering case study](https://github.com/asjad-rehman/engineering-portfolio/tree/main/case-studies/daycommand).

See the [public evaluation protocol](EVALUATION.md) and its standalone scoring tool.\n\n## Licensing and provenance

The recorded training configuration identifies [mlx-community/Qwen2.5-1.5B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit) as the starting checkpoint. Both that model card and the [Qwen Instruct upstream model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) identify Apache 2.0. The v3 release was fine-tuned and converted into a Q4_K_M GGUF.

The exact upstream revision and the release's accompanying license and notice files still need to be confirmed. The upstream license labels describe the upstream checkpoints. This repository makes no new licensing grant for the fine-tuned artifact or private training materials. Before repackaging or redistribution, verify provenance, retain applicable attribution and notices, include the upstream license where required, and identify modifications.
