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

## Licensing

The repository currently has no license file. Verify the exact upstream checkpoint and its terms, and confirm the fine-tuned artifact’s redistribution terms with the maintainer before reuse or redistribution.
