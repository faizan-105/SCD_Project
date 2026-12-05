"""Run held-out scorer prompts with a Hugging Face causal language model."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def read_messages(path: Path):
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            messages = row["messages"]
            prompt = [message for message in messages if message.get("role") != "assistant"]
            if (not any(message.get("role") == "system" for message in prompt)
                    or not any(message.get("role") == "user" for message in prompt)):
                raise ValueError("Evaluation prompts need system and user messages")
            yield prompt
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise ValueError(f"Invalid evaluation input at {path}:{line_number}") from exc


def run(gold: Path, output: Path, model_name_or_path: str, max_new_tokens: int) -> int:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for this runner; select a Kaggle GPU accelerator")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    tokenizer = AutoTokenizer.from_pretrained(model_name_or_path)
    model = AutoModelForCausalLM.from_pretrained(
        model_name_or_path,
        torch_dtype=dtype,
        device_map="auto",
    )
    model.eval()
    output.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with output.open("w", encoding="utf-8", newline="\n") as handle:
        for index, messages in enumerate(read_messages(gold), start=1):
            encoded = tokenizer.apply_chat_template(
                messages,
                add_generation_prompt=True,
                return_tensors="pt",
                return_dict=True,
            )
            encoded = {key: value.to(model.device) for key, value in encoded.items()}
            started = time.perf_counter()
            with torch.inference_mode():
                generated = model.generate(
                    **encoded,
                    do_sample=False,
                    max_new_tokens=max_new_tokens,
                    pad_token_id=tokenizer.eos_token_id,
                )
            prompt_length = encoded["input_ids"].shape[1]
            raw = tokenizer.decode(generated[0][prompt_length:], skip_special_tokens=True)
            latency = round((time.perf_counter() - started) * 1000)
            handle.write(json.dumps({"raw": raw, "latency_ms": latency, "cost_usd": 0}, ensure_ascii=False) + "\n")
            handle.flush()
            total += 1
            print(f"{index}: {latency} ms", flush=True)
    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path, help="idea_eval.jsonl from prepare_dataset.py")
    parser.add_argument("output", type=Path, help="Prediction JSONL output path")
    parser.add_argument("--model", required=True, help="Hugging Face model name or local merged-model path")
    parser.add_argument("--max-new-tokens", type=int, default=256)
    args = parser.parse_args()
    count = run(args.gold, args.output, args.model, args.max_new_tokens)
    print(json.dumps({"model": args.model, "predictions": count, "cost_usd": 0}))


if __name__ == "__main__":
    main()
