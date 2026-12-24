# Shard B: Codex teammate

You run blocks 44-86 on the four Codex models, using your own Codex plan. That is 2,129 cases per model, or 8,516 requests. Your teammate runs the same blocks on the Claude models. You do not need a Claude login, and the two of you can start at different times.

Expect about 15 hours of running time, plus pauses whenever your plan reaches a usage limit. The run will use a lot of your allowance.

## 1. Install

You need an Apple silicon Mac (M1 or newer) with about 15 GB free.

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), open and running
- [Python](https://www.python.org/downloads/) 3.11 or newer (check with `python3 --version`)
- The Codex CLI: `brew install --cask codex`

## 2. Copy the code to your Mac

Open Terminal in the shared ISEF folder (in Finder, right-click the folder and choose "New Terminal at Folder"). Then run:

```sh
mkdir -p ~/isef-ct-run && cp -R ct_benchmark agent_benchmark ~/isef-ct-run/
cd ~/isef-ct-run
```

Run every later command from `~/isef-ct-run`. The copy avoids Google Drive removing files from your Mac during the run. Do not edit the copied files, because the runner refuses to start if they change.

## 3. Sign in

Use a normal terminal, not an AI assistant. This login is separate from your everyday one. Never share it, or put it in Drive or Git.

```sh
mkdir -p ~/.config/isef-ct/codex && chmod 700 ~/.config/isef-ct ~/.config/isef-ct/codex
```

Sign in by opening the link this prints and entering the code:

```sh
CODEX_HOME=~/.config/isef-ct/codex command codex login --device-auth -c 'cli_auth_credentials_store="file"'
```

Check that the file exists and is not empty:

```sh
ls -l ~/.config/isef-ct/codex/auth.json
```

## 4. Set up and check

Run these one at a time. Stop and tell Ronit if one fails. The first downloads about 4 GB.

```sh
python3 agent_benchmark/benchmark.py prepare
python3 ct_benchmark/ct.py prepare
python3 ct_benchmark/ct.py doctor
python3 ct_benchmark/ct.py capture
python3 ct_benchmark/ct.py live --provider codex
```

`doctor` and `capture` test both providers but need no login and use no allowance. `live` sends four short requests from your plan.

## 5. Run

Keep the Mac plugged in with the lid open and Docker running.

```sh
caffeinate -i python3 ct_benchmark/ct.py run --shard B --provider codex
```

- **To stop:** press Ctrl-C once and wait for the current request to finish.
- **To resume:** run the same command again. Finished cases are not repeated.
- **If it pauses at a usage limit:** wait for the limit to reset, then resume.
- **If it pauses for any other reason:** send Ronit the message before resuming.
- **Do not** run this on a second Mac, delete the results, or start over. Each model's first answer is final.

## 6. Send the results

When it prints "Selected blocks complete", run:

```sh
cp ~/Library/Application\ Support/ISEF/ct_benchmark/runs/evaluation-B/run.sqlite ~/Downloads/evaluation-B-codex.sqlite
```

Send `evaluation-B-codex.sqlite` to Ronit. Copy it only after the run has stopped. It contains model answers, not your login.
