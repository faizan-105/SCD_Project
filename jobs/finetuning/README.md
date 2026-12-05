# M10 scorer fine-tuning preparation

The preparation step validates labels and reserves at least 60 `hand_checked=true` rows exclusively for evaluation. It isolates the split by normalized idea and balances the hand-checked set across all six dimensions where the data permits. It exports the disjoint rows as chat-format JSONL for a LoRA/QLoRA run and writes a row-count summary. The script does not invent examples or silently lower the assignment minimum.

## CSV fields

`idea`, `dimension`, `evidence_json`, `score`, `confidence`, `evidence_ids_json`, `reason`, `hand_checked`

`evidence_json` and `evidence_ids_json` are JSON arrays. Evidence objects must contain `evidence_id`, `card_id`, `quote`, `source`, and `url`; every target ID must exist in the supplied objects. `profile_json` is optional and defaults to `{}`. Example dimensions are the six rubric keys in `services/scorer/rubrics/`. Scores must be 0–5 and confidence 0–1. Hand-check examples should have labels reviewed by a team member against the cited public evidence.

## Generate and review local draft labels

With the Compose knowledge database available and local Ollama serving `llama3.2:3b`, run:

```powershell
python jobs/finetuning/generate_draft_labels.py
```

The script selects 50 available public cards and writes 300 provisional rows (six rubric dimensions per card) to the ignored project-local path `jobs/finetuning/data/score_examples_draft.csv`. These are model-proposed labels, not ground truth; each idea uses one public card, so the labels are not sufficient to claim market validation. Existing complete idea rows are preserved on reruns. Review the 60 rows marked `HOLDOUT_CANDIDATE` against each card's URL and correct scores/reasons where needed. Set `hand_checked=true` only for rows a teammate has actually reviewed. The remaining 240 `TRAIN_CANDIDATE` rows are not used as the held-out evaluation set.

Once at least 60 rows covering all six dimensions have been reviewed, prepare the idea-isolated train/evaluation files with the command below. The script will refuse to proceed if the review or row-count requirements are unmet.

```powershell
python jobs/finetuning/prepare_dataset.py jobs/finetuning/data/score_examples_draft.csv
```

## Prepare and train

```powershell
python -m pip install -r jobs/finetuning/requirements.txt
python jobs/finetuning/prepare_dataset.py path\to\curated_examples.csv
```

This creates `jobs/finetuning/data/idea_train.jsonl`, `idea_eval.jsonl`, `dataset_summary.json`, and LLaMA Factory's `dataset_info.json`. The examples include the same system rubric and user prompt structure used by M10. The default requires 300 total labeled rows, at least 240 training rows, and at least 60 reviewed evaluation rows; repeated rows for a held-out idea are never put in training. The splitter also refuses to hold out the last example of any observed dimension/score label, keeping each observed label represented in training. The pinned recipe uses Qwen2.5-1.5B-Instruct and 4-bit LoRA/QLoRA. Run it in a supported LLaMA Factory v0.9.5 environment from the repository root:

```powershell
llamafactory-cli train jobs/finetuning/qwen2_5_1_5b_lora.yaml
llamafactory-cli export jobs/finetuning/qwen2_5_1_5b_merge.yaml
```

Training requires a supported CUDA environment for this QLoRA configuration. LLaMA Factory's data guide documents registering custom ShareGPT data in `dataset_info.json`, and its examples document QLoRA and adapter export: [dataset format](https://github.com/hiyouga/LlamaFactory/blob/main/data/README.md), [QLoRA examples](https://github.com/hiyouga/LlamaFactory/blob/main/examples/README.md), [v0.9.5 release](https://github.com/hiyouga/LlamaFactory/releases/tag/v0.9.5). Keep the held-out ideas out of training and record trainer, seed, hyperparameters, hardware, time, and evaluation metrics in the report.

### Kaggle GPU workflow

The project laptop has Intel Iris Xe graphics and cannot run this CUDA recipe. Kaggle documents a free GPU accelerator for Notebooks; availability can be queued or limited. In Kaggle, create a **private** dataset with these three files from `jobs/finetuning/data/`:

- `idea_train.jsonl`
- `idea_eval.jsonl`
- `dataset_info.json`

Create a Notebook, attach that dataset under **Settings → Input**, set **Accelerator → GPU**, and enable Internet so the repository, trainer, and Qwen checkpoint can download. Do not upload `.env`, account credentials, or unrelated local data.

Run these cells in order:

```python
!nvidia-smi
!git clone --depth 1 --branch docs/finalization-runbook https://github.com/faizan-105/SCD_Project.git /kaggle/working/SCD_Project
!git clone --depth 1 --branch v0.9.5 https://github.com/hiyouga/LLaMA-Factory.git /kaggle/working/LLaMA-Factory
%cd /kaggle/working/LLaMA-Factory
!pip install hatchling
!pip install -e ".[torch,metrics]" --no-build-isolation
```

```python
import glob, pathlib, shutil
source = pathlib.Path(glob.glob('/kaggle/input/*/idea_train.jsonl')[0]).parent
target = pathlib.Path('/kaggle/working/SCD_Project/jobs/finetuning/data')
target.mkdir(parents=True, exist_ok=True)
for name in ('idea_train.jsonl', 'idea_eval.jsonl', 'dataset_info.json'):
    shutil.copy2(source / name, target / name)
```

```python
%cd /kaggle/working/SCD_Project
!llamafactory-cli train jobs/finetuning/qwen2_5_1_5b_lora.yaml
!llamafactory-cli export jobs/finetuning/qwen2_5_1_5b_merge.yaml
```

To compare the base and merged fine-tuned model on the same held-out prompts, use the repository's `run_hf_predictions.py` and run:

```python
!python jobs/finetuning/run_hf_predictions.py jobs/finetuning/data/idea_eval.jsonl jobs/finetuning/predictions/base.jsonl --model Qwen/Qwen2.5-1.5B-Instruct
!python jobs/finetuning/run_hf_predictions.py jobs/finetuning/data/idea_eval.jsonl jobs/finetuning/predictions/fine_tuned.jsonl --model jobs/finetuning/output/qwen2.5-1.5b-merged
!python jobs/finetuning/evaluate_model.py jobs/finetuning/data/idea_eval.jsonl jobs/finetuning/predictions/base.jsonl --label base --output jobs/finetuning/results/base.json
!python jobs/finetuning/evaluate_model.py jobs/finetuning/data/idea_eval.jsonl jobs/finetuning/predictions/fine_tuned.jsonl --label fine_tuned --output jobs/finetuning/results/fine_tuned.json
!python jobs/finetuning/compare_metrics.py jobs/finetuning/results/base.json jobs/finetuning/results/fine_tuned.json --output jobs/finetuning/results/comparison.csv
```

The comparison runner records zero hosted cost for local models. A hosted row must only be added if a no-cost provider is verified or the team separately approves its cost. Save the prediction files and metrics as Notebook outputs, then retain the compact results under `eval/finetuning/`. The current Screenshot 15 records the two local models; hosted evaluation was omitted to honor the team's zero-cost requirement and is explicitly marked as a limitation.

Convert the merged model to GGUF with llama.cpp (`convert_hf_to_gguf.py` then `llama-quantize` using `Q4_K_M`). These examples assume a sibling `llama.cpp` directory at the repository root; build its Windows tools first or run the conversion in WSL. Place the quantized output at `jobs/finetuning/output/qwen2.5-1.5b-finetuned-q4_k_m.gguf`, then import it into the already installed Ollama:

```powershell
python llama.cpp/convert_hf_to_gguf.py jobs/finetuning/output/qwen2.5-1.5b-merged --outfile jobs/finetuning/output/qwen2.5-1.5b-finetuned-f16.gguf --outtype f16
llama.cpp/build/bin/llama-quantize.exe jobs/finetuning/output/qwen2.5-1.5b-finetuned-f16.gguf jobs/finetuning/output/qwen2.5-1.5b-finetuned-q4_k_m.gguf Q4_K_M
Set-Location jobs/finetuning
ollama create idea-scorer-ft -f Modelfile
```

Set `OLLAMA_MODEL=idea-scorer-ft` in `.env` for Compose or `ollama-model` in the Minikube scorer ConfigMap. Ollama documents loading GGUF with a Modelfile and `ollama create`: [GGUF import](https://ollama.com/blog/improved-performance-and-model-support-with-gguf).

Training and model conversion are intentionally not run in CI: they require the team’s reviewed labels, a selected model, and local compute. The app continues to support the installed Ollama model and hosted fallback until a fine-tuned model is available.

## Compare model outputs

Save one JSONL prediction per evaluation row, preserving row order:

```json
{"raw":"{\"score\":4,\"confidence\":0.8,\"evidence_ids\":[\"card-1#c0\"],\"reason\":\"...\"}","latency_ms":420,"cost_usd":0}
```

Run the same held-out examples through the base, fine-tuned, and hosted fallback models, then calculate comparable metrics:

```powershell
python jobs/finetuning/evaluate_model.py jobs/finetuning/data/idea_eval.jsonl predictions\base.jsonl --label base --output results\base.json
python jobs/finetuning/evaluate_model.py jobs/finetuning/data/idea_eval.jsonl predictions\fine_tuned.jsonl --label fine_tuned --output results\fine_tuned.json
python jobs/finetuning/evaluate_model.py jobs/finetuning/data/idea_eval.jsonl predictions\hosted.jsonl --label hosted_fallback --output results\hosted.json
```

Generate predictions from the same rows before scoring them. Local models call Ollama directly; hosted calls go through M5 on the loopback-only `localhost:8001` port, so credentials remain in the tool layer. The hosted model name must match `HOSTED_MODEL` in `.env`; supply the model's current input/output USD-per-million rates to avoid recording a zero cost:

```powershell
python jobs/finetuning/run_predictions.py jobs/finetuning/data/idea_eval.jsonl jobs/finetuning/predictions/base.jsonl --provider ollama --model YOUR_BASE_OLLAMA_TAG
python jobs/finetuning/run_predictions.py jobs/finetuning/data/idea_eval.jsonl jobs/finetuning/predictions/fine_tuned.jsonl --provider ollama --model idea-scorer-ft
python jobs/finetuning/run_predictions.py jobs/finetuning/data/idea_eval.jsonl jobs/finetuning/predictions/hosted.jsonl --provider hosted --model YOUR_CONFIGURED_HOSTED_MODEL --input-rate YOUR_CURRENT_INPUT_RATE --output-rate YOUR_CURRENT_OUTPUT_RATE
```

Update the hosted command to use the same model and current rates configured in `.env`. Then evaluate each saved prediction file using the commands above. The report includes MAE, within-one-point rate, score coverage, valid JSON and score-schema rates, supplied-evidence-ID precision, latency, cost, and dimension-level MAE. Keep prediction files and result summaries as project evidence; do not commit source credentials.
