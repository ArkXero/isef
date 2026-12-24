# Cloud CLI transport probe

`probe.py` was used for a one-case transport and usage check, not a benchmark. It sends the first Task 1 case to cloud providers and writes raw outputs to a timestamped local run directory. It consumes subscription allowance. It is not a resumable or locked evaluation runner.

The December 24 probe observed Codex `exec` tool calls despite disabling both `shell_tool` and `unified_exec`; the latter was disabled after the first probe and tested again. Do not use the probe as evidence of tool isolation or run a full evaluation with it. One Claude response included prose and was not a valid strict JSON array. Build and verify tool restrictions, strict output validation, saved first outcomes, and a frozen sampling and account-sharding plan before collecting benchmark results. The same case was tested repeatedly and should remain labeled as a smoke case, not an untouched evaluation observation.
