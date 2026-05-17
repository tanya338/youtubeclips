# Podcast → Shorts Workflow

A batch pipeline that turns a back catalog of YouTube podcast episodes into a queue of vertical Shorts. The automated half (download, transcribe, AI-pick the best moments, cut horizontal mp4s with SRTs) runs unattended; the polish half (vertical reframe, animated captions, b-roll) happens in CapCut, guided by a production manifest the pipeline writes for you.

## Why this split

Auto-reframe to 9:16 with consistent speaker tracking, word-by-word animated captions, and contextual b-roll are all things humans still do meaningfully better than fully automated pipelines. CapCut's auto-reframe + auto-captions are excellent and free, and you can blast through a manifest of 8 pre-cut clips per episode in ~15 min each. What the script handles is the slow, mechanical parts: scraping, transcribing, and combing through hours of audio to find the moments worth cutting.

## Data flow

```
yt-dlp                     faster-whisper                 Claude                     ffmpeg
   │                              │                          │                          │
   ▼                              ▼                          ▼                          ▼
episodes/<id>/<id>.mp4   →   transcript.json    →     clips.json         →    clips/<id>_clip01.mp4
                                                                                clips/<id>_clip01.srt
                                                                                clips/production_manifest.csv
                                                                                          │
                                                                                          ▼
                                                                                    CapCut import
                                                                                  (reframe + captions + b-roll)
                                                                                          │
                                                                                          ▼
                                                                             clips/vertical/<id>_clip01.mp4
                                                                                          │
                                                                                          ▼
                                                                                  YouTube Data API
                                                                              (unlisted draft uploads)
```

Each stage is idempotent and caches its output, so if a step fails halfway through a back catalog you can re-run and it'll pick up where it left off.

## Tool choices

**yt-dlp** for ingest — handles playlists, channels, and resume logic; writes `info.json` per episode so we keep titles/descriptions/chapters for later.

**faster-whisper (large-v3)** for transcription — CTranslate2-backed, ~4× faster than vanilla Whisper at the same quality, and emits word-level timestamps that we need for accurate clip boundaries and caption timing. Runs on CPU if you don't have a GPU; it's slow but unattended is fine.

**Claude (Sonnet 4.6)** for clip selection — long context lets us feed an entire 2-hour transcript in one shot and rank candidate moments against a rubric you control (in `config.yaml`). The model returns JSON with start/end, hook line, why-it-works, and b-roll cue suggestions.

**ffmpeg** for the actual cuts — keyframe-accurate re-encoding so trimmed clips are clean for CapCut import.

## What the production manifest gives you

`clips/production_manifest.csv` is the file you open before each CapCut session. Per row:

- `title`, `hook`, `why_it_works` — for thumbnail copy and Shorts caption
- `duration_s` — sanity check against the 60s Shorts limit
- `broll_cues` — phrases the model flagged as needing visuals, with suggestions (e.g. "when he says 'the entire AWS bill' — show an AWS console screenshot")
- paths to the horizontal mp4 and SRT for each clip

## CapCut hand-off (per clip, ~10-15 min)

1. Import the horizontal mp4 into a new 9:16 project.
2. Apply **Auto reframe** (CapCut: Video → Smart tools → Auto reframe → Portrait). Tracks the active speaker.
3. Drag in the SRT file → captions show up word-perfect; restyle with one of the Shorts-style templates (Captions → Effects).
4. Walk down the `broll_cues` for that clip and drop in stock/screen-recorded b-roll on the cue phrases.
5. Export 1080×1920, 30 fps.

The SRT timing is already aligned to the cut, so captions don't need re-syncing.

## Running it

```bash
# 1. install
pip install -r requirements.txt
brew install ffmpeg yt-dlp        # macOS; or apt/choco

# 2. configure
cp config.example.yaml config.yaml
# edit: add channel URL or specific video URLs, tweak rubric
export ANTHROPIC_API_KEY=sk-ant-...

# 3. run the auto half (each stage is resumable)
python 1_download.py
python 2_transcribe.py
python 3_select_clips.py
python 4_export_clips.py

# → ./clips/*.mp4, *.srt, production_manifest.csv

# 4. polish in CapCut (per clip — see hand-off above)
# Save vertical renders to ./clips/vertical/<same_basename>.mp4

# 5. upload as unlisted drafts (see "YouTube upload setup" below)
python 5_upload.py
```

## YouTube upload setup (one-time)

1. Go to <https://console.cloud.google.com/> → create a project (any name).
2. APIs & Services → Library → search "YouTube Data API v3" → Enable.
3. APIs & Services → OAuth consent screen → External → fill in app name and your email. Add your Google account under "Test users".
4. APIs & Services → Credentials → Create Credentials → OAuth client ID → Desktop app. Download the JSON, save it as `client_secrets.json` in this folder.
5. First run of `5_upload.py` opens a browser, you grant access, and a refresh token is cached in `.yt_token.json`. Future runs are unattended.

Quota note: the free YouTube API tier gives 10,000 units/day and each upload costs ~1,600 units, so you get ~6 uploads/day before you'd need to request a quota increase. Spread big batches over several days, or request the increase via the Cloud Console.

## Cost / time estimates (per 2-hour episode)

| Stage          | Time (M1 Mac, no GPU) | Time (RTX 4070) | $$$                       |
|----------------|-----------------------|-----------------|---------------------------|
| Download       | 2–5 min               | same            | free                      |
| Transcribe     | 25–40 min             | 3–5 min         | free                      |
| Clip selection | 30 sec                | 30 sec          | ~$0.15 of Anthropic API   |
| Cut + SRT      | 1 min                 | 1 min           | free                      |
| **Total auto** | **~40 min**           | **~10 min**     | **~$0.15**                |
| CapCut polish  | ~12 min × 8 clips     |                 | free (CapCut Pro optional)|

## Knobs worth tuning

- **`clips_per_episode`** — start at 8, drop to 5 if you find the bottom of the ranked list is weak.
- **`min/max_clip_seconds`** — Shorts max is 60s, so capping at 55 leaves room for a title card. Some pipelines do 90s and let the algorithm decide if it ends up as a Short or a regular video.
- **`rubric`** — the single biggest lever. Edit it to match the show's voice. Adding negative examples ("avoid: long setups that pay off only if you know the guest") meaningfully sharpens the picks.

## Extending later

- Swap step 4 for an auto-reframe library (e.g. `autoflip`, `videocut`, or DaVinci Resolve's Smart Reframe via its scripting API) to eliminate the manual reframe step entirely.
- Add a step 5 that uses the YouTube Data API to upload as unlisted drafts with titles/descriptions pre-filled from the manifest.
- Add per-speaker diarization with `pyannote.audio` if you want clips that only feature the guest, not the host.
