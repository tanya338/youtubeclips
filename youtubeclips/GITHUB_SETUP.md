# Running the pipeline on GitHub (Codespaces)

This walks you through setting up the workflow as a GitHub repo and running it in a Codespace — a cloud VS Code that GitHub spins up for you with Python, ffmpeg, and yt-dlp pre-installed. Total time the first time: about 20 minutes. Every run after that is a one-click open.

## What you'll need

- A GitHub account (free): <https://github.com/signup>
- An Anthropic API key: <https://console.anthropic.com/> → API Keys → Create
- Your Mac, for the CapCut polish step at the end

## Step 1 — Create the repo

1. Go to <https://github.com/new>.
2. Repository name: `podcast-shorts` (or whatever you like).
3. Set it to **Private**. Click *Create repository*.
4. On the next page, click **uploading an existing file** (the link in the "Quick setup" box).
5. Drag every file from this project's folder into the upload area:
   - `WORKFLOW.md`
   - `GITHUB_SETUP.md` (this file)
   - `requirements.txt`
   - `config.yaml`
   - `config.example.yaml`
   - `1_download.py`
   - `2_transcribe.py`
   - `3_select_clips.py`
   - `4_export_clips.py`
   - `5_upload.py`
   - `.gitignore`
   - `.devcontainer/devcontainer.json` *(make sure this lands inside a `.devcontainer/` folder — when dragging on Mac, drag the whole `.devcontainer` folder rather than the JSON alone)*
6. Scroll down → click **Commit changes**.

## Step 2 — Add your Anthropic API key as a secret

This lets the cloud environment use your API key without it ever being written into the code or visible in the repo.

1. In your new repo, click **Settings** (top right tabs).
2. Left sidebar: **Secrets and variables** → **Codespaces**.
3. Click **New repository secret**.
4. Name: `ANTHROPIC_API_KEY`
5. Secret: paste your key (starts with `sk-ant-...`).
6. Click **Add secret**.

## Step 3 — Open a Codespace

1. Back on your repo's main page, click the green **Code** button.
2. Switch to the **Codespaces** tab.
3. Click **Create codespace on main**.
4. Wait ~2 minutes. You'll see a setup log scroll by — that's the devcontainer installing Python deps and ffmpeg. When it stops, you have a full VS Code in your browser.

## Step 4 — Run the pipeline

In the Codespace's bottom terminal panel, run each script in order. (Click on a `.py` file in the file tree on the left and hit the ▶ play button top-right if you'd rather click than type.)

```
python 1_download.py
python 2_transcribe.py
python 3_select_clips.py
python 4_export_clips.py
```

What happens at each step:

1. **Download** — pulls the YouTube videos from your `config.yaml` into `episodes/`. Few minutes per episode.
2. **Transcribe** — Whisper writes word-level timestamps to `episodes/<id>/transcript.json`. On a free Codespace this takes ~35 min per 2-hour episode. Coffee break.
3. **Select clips** — Claude reads each transcript and writes `clips.json` with the top 8 moments. ~30 seconds.
4. **Export** — ffmpeg cuts the horizontal clips and writes SRTs. ~1 min per clip.

When step 4 finishes, you have a `clips/` folder with `.mp4`s, `.srt`s, and `production_manifest.csv`.

## Step 5 — Get the clips onto your Mac for CapCut

In the file tree on the left, right-click the `clips` folder → **Download...**. The browser zips it and downloads it to your Mac.

Now follow the CapCut hand-off in `WORKFLOW.md` — open each horizontal mp4, apply auto-reframe to portrait, drag in the matching SRT for captions, drop in b-roll on the cues from `production_manifest.csv`, export 1080×1920.

## Step 6 — Upload finished Shorts

Easiest path for now: log into YouTube Studio in your browser, drag in each finished vertical mp4, and copy the title + hook from `production_manifest.csv` into the title/description fields. ~2 min per upload, no extra setup.

If you start posting more than ~5 clips a week, the OAuth-based `5_upload.py` script is worth wiring up — but it needs a one-time browser auth flow that's awkward to do from a Codespace, so you'd run it from your Mac. Cross that bridge when you're publishing regularly.

## When you want to run another batch

1. Open the repo on GitHub.
2. Click `config.yaml` → pencil icon → swap in new URLs → commit.
3. Click **Code** → **Codespaces** tab → click your existing Codespace (or *Create codespace on main* if you deleted the old one).
4. Run the four scripts again. The pipeline skips anything it's already processed, so re-runs are safe.

## Costs

- **Codespaces**: Free tier gives 120 core-hours/month on a 2-core machine, which is roughly 60 hours of wall-clock time. The 4-core machine the devcontainer asks for halves that to ~30 hours/month free. One 2-hour episode through the full pipeline is ~50 min of compute, so the free tier covers ~30 episodes/month.
- **Anthropic API**: ~$0.15 per episode for clip selection. 30 episodes ≈ $4.50.
- **YouTube**: free.

## Gotchas

- **Codespace shuts down** after 30 min of inactivity by default. That's fine — your files persist. Just open it back up; the pipeline resumes from where it left off because every stage is cached.
- **Storage**: Codespaces have 32GB by default. A few 2-hour 1080p episodes + transcripts is ~5GB; you're fine. If you're processing 50+ episodes, delete the `episodes/<id>/<id>.mp4` files after step 4 — you don't need them past the cut step.
- **Long transcription times**: this is the slow step. If you're doing a back catalog, queue the scripts and let it run overnight. The Codespace will keep going as long as the browser tab stays open. To run truly unattended, switch to the GitHub Actions path instead (ask and I'll add a workflow YAML).
