# Advice experiment, shard C: Claude teammate

You run blocks 11-20 on the four Claude models, using your own Claude plan: 500 cases per model, or 6,200 requests. Your teammate runs shard B on the Codex models. You do not need a Codex login or any API key, and the two of you can start at different times.

This is separate from the main benchmark's shard B. Expect about 6.5 hours of running time, plus pauses whenever your plan reaches a usage limit.

If this Mac already ran a benchmark shard, skip steps 1 and 3. Do not run this at the same time as a benchmark shard, because they share the same plan limit.

## 1. Install

You need an Apple silicon Mac (M1 or newer) with about 15 GB free.

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), open and running
- [Python](https://www.python.org/downloads/) 3.11 or newer (check with `python3 --version`)
- The Claude CLI: `curl -fsSL https://claude.ai/install.sh | bash`

## 2. Copy the code to your Mac

Open Terminal in the shared ISEF folder (in Finder, right-click the folder and choose "New Terminal at Folder"). Then run:

```sh
mkdir -p ~/isef-ct-run && cp -R ct_benchmark agent_benchmark classifier_advice ~/isef-ct-run/
cd ~/isef-ct-run
```

Run every later command from `~/isef-ct-run`. The copy avoids Google Drive removing files from your Mac during the run. Do not edit the copied files, because the runner refuses to start if they change.

## 3. Sign in

Use a normal terminal, not an AI assistant. This login is separate from your everyday one. Never share it, or put it in Drive or Git.

```sh
mkdir -p ~/.config/isef-ct && chmod 700 ~/.config/isef-ct
```

Sign in, then copy the token it prints:

```sh
command claude setup-token
```

With the token still on the clipboard, save it with the command below. If you copy the command from here, paste it, then copy the token again before pressing Return:

```sh
(umask 077; pbpaste > ~/.config/isef-ct/claude_token)
```

Check that the file exists and is not empty:

```sh
ls -l ~/.config/isef-ct/claude_token
```

## 4. Set up and check

Run these one at a time. Stop and tell Ronit if one fails. The first downloads about 4 GB.

```sh
python3 agent_benchmark/benchmark.py prepare
python3 ct_benchmark/ct.py prepare
python3 ct_benchmark/ct.py doctor
python3 ct_benchmark/ct.py capture
python3 ct_benchmark/ct.py live --provider claude
```

`doctor` and `capture` test both providers but need no login and use no allowance. `live` sends four short requests from your plan.

## 5. Run

Keep the Mac plugged in with the lid open and Docker running.

```sh
caffeinate -i python3 classifier_advice/experiment.py run --shard C
```

- **To stop:** press Ctrl-C once and wait for the current request to finish.
- **To resume:** run the same command again. Finished cases are not repeated.
- **If it pauses at a usage limit:** wait for the limit to reset, then resume.
- **If it pauses for any other reason:** send Ronit the message before resuming.
- **Do not** run this on a second Mac, delete the results, or start over. Each model's first answer is final.

## 6. Send the results

When it prints "Shard C complete", run:

```sh
cp ~/Library/Application\ Support/ISEF/classifier_advice/runs/shard-C/run.sqlite ~/Downloads/advice-C.sqlite
```

Send `advice-C.sqlite` to Ronit. Copy it only after the run has stopped. It contains model answers, not your login.
