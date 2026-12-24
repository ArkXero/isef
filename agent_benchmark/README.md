# Offline MedSG-Bench agent environment

Run from the ISEF repository root with Docker Desktop open and Python 3.11 or newer.

```sh
# Collect ten cases from Task 1.
python3 agent_benchmark/benchmark.py run --task 1 --limit 10 --run-id task1-batch

# Collect all 9,630 cases from the pinned public evaluation release.
python3 agent_benchmark/benchmark.py run
```

Repeat the same command to resume. The runner commits each completed case to SQLite immediately and exports `predictions.json` and `metrics.json` when it exits. Read the live ledger or wait for the exports. The default run folder is `~/Library/Application Support/ISEF/agent_benchmark/runs/baseline/`. Named runs use `runs/<run-id>/`. A changed container, runner, or case selection requires a new run ID. `--task 1 --task 3` selects specific tasks. `--smoke` uses a separately labeled run with the first case per selected task. Use smoke outputs only to verify the pipeline.

## Installed components

- The eight evaluation JSON files and image ZIPs are staged locally. The runner checks every image reference. `sources.json` pins their Hugging Face commit and checksums. Only the evaluation release is needed. [MedSG-Bench data](https://huggingface.co/datasets/MedSG-Bench/MedSG-Bench)
- The authors' evaluation source is checked out at commit `18463be7ffe2e75e179d04cf49983493634eed76` under `upstream/MedSG-Bench/` in the local asset directory. Their GPU evaluator uses CUDA and FlashAttention 2 for Qwen. This Mac setup uses a separate CPU runner with quantized Qwen2.5-VL-3B-Instruct through llama.cpp. It reports mean IoU and accuracy at IoU 0.3, 0.5, and 0.7 per task. It uses normalized integer coordinates and constrained JSON output. Treat this configuration as a local baseline, with its own model, decoding, and input settings. A full CPU run can take more than a day. llama.cpp warns that its default image-token budget can affect Qwen-VL grounding. [Upstream evaluator](https://github.com/Yuejingkun/MedSG-Bench/blob/18463be7ffe2e75e179d04cf49983493634eed76/eval/MedSG_Bench.py) · [GGUF checkpoint](https://huggingface.co/ggml-org/Qwen2.5-VL-3B-Instruct-GGUF)
- The local `paper/` directory contains the authors' arXiv source bundle and its 22-page Tectonic build, `neurips_2025.pdf`, plus the 38-page proceedings version, `MedSG-Bench-NeurIPS-2025.pdf`. The source build emitted layout warnings. [arXiv source](https://arxiv.org/abs/2505.11852) · [NeurIPS proceedings](https://proceedings.neurips.cc/paper_files/paper/2025/file/6c22b0280d0d7d9e0c3126b1e92df1a0-Paper-Datasets_and_Benchmarks_Track.pdf)

## Isolation and evidence

The runtime uses Docker's `none` network, a read-only root filesystem, an unprivileged user, and no added capabilities. The two pinned model files are the only host mounts, both read-only. The host streams each case's question and PNG pixel data in release order. It keeps the reference boxes, ancillary fields, original paths, and scoring code on the host. The model processes independent requests with a local loopback server and has no search or shell tools. The isolation check probes external and host connections, a host-only scorer file, and root filesystem writes. Isolation blocks live retrieval. The public benchmark may still overlap model training data. [Docker network isolation](https://docs.docker.com/engine/network/drivers/none/)

The ledger stores the model's raw text, latency, usage, first outcome, and IoU. Invalid boxes count as zero in reported metrics. A transport error is recorded and stops the run so the log can be inspected. Resuming keeps that case's first outcome and continues the remaining cases. The run plan records the asset revisions, runner hash, and image ID. Use a new run ID for new experimental settings.

```sh
# Verify the installation and isolation without model inference.
python3 agent_benchmark/benchmark.py doctor
python3 -m unittest discover -s agent_benchmark -v

# Reinstall or verify the assets and build the container on a new machine.
python3 agent_benchmark/benchmark.py prepare
```

Only `prepare` needs network access. `ISEF_AGENT_HOME` can point to a different local storage location for assets and runs. Use local storage for the SQLite ledger.

## BodyMaps availability

The public AbdomenAtlas 2.0 CT and label download endpoints both served bytes on December 2, 2026 without authentication. The CT shard tested was `AbdomenAtlas2.0Mini_ct_00000001_00000500.tar.gz`. The label archive responded over HTTPS. The full release's documented storage requirement is about 400 GB. This Mac had about 210 GiB free, so the full release was left at its public source. [Release instructions](https://github.com/BodyMaps/AbdomenAtlas2.0) · [Public CT shards](https://huggingface.co/datasets/MrGiovanni/AbdomenAtlas2.0Mini)

The GitHub repository `ArkXero/BodyMaps-CT-Viewer` contains the viewer and records the supplied sample. The matching local `~/Downloads/BDMAP_00000338.zip` passed archive validation and matched the documented SHA-256. It contains a CT volume and nine organ masks. It was checked for availability and kept out of the MedSG run. Separately, the Johns Hopkins BodyMaps browser library requires an account to open individual studies. Account access to any restricted collection remains unverified. [GitHub viewer](https://github.com/ArkXero/BodyMaps-CT-Viewer) · [BodyMaps library](https://bodymaps.wse.jhu.edu/)

MedSG-Bench scores bounding boxes on its released image sequences. AbdomenAtlas supplies volumetric scans and masks for a separate evaluation. Before running a BodyMaps experiment, define its case cohort and evaluation protocol.
