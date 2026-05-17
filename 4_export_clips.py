"""Cut horizontal mp4s + write SRTs + emit a production manifest.

Output goes to clips/ — drop each .mp4 + .srt pair into CapCut for the
vertical reframe + animated caption restyle + b-roll pass.
"""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import yaml


def srt_ts(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def words_in_window(segments, start: float, end: float):
    for seg in segments:
        for w in seg.get("words", []):
            if w["end"] > start and w["start"] < end:
                yield w


def write_srt(words, clip_start: float, srt_path: Path, words_per_cue: int = 3) -> None:
    """Group ~3 words per cue — readable rhythm for Shorts-style captions."""
    cues = []
    bucket = []
    for w in words:
        bucket.append(w)
        if len(bucket) >= words_per_cue:
            cues.append(bucket)
            bucket = []
    if bucket:
        cues.append(bucket)

    out_lines = []
    for i, cue in enumerate(cues, 1):
        a = max(0.0, cue[0]["start"] - clip_start)
        b = max(a + 0.05, cue[-1]["end"] - clip_start)
        text = "".join(w["word"] for w in cue).strip().upper()
        out_lines.append(f"{i}\n{srt_ts(a)} --> {srt_ts(b)}\n{text}\n")
    srt_path.write_text("\n".join(out_lines))


def cut_clip(src_video: Path, start: float, end: float, out_path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-ss", f"{start:.3f}",
            "-to", f"{end:.3f}",
            "-i", str(src_video),
            "-c:v", "libx264",
            "-c:a", "aac",
            "-preset", "fast",
            "-crf", "18",
            "-movflags", "+faststart",
            str(out_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--episodes", default="./episodes")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))["export"]
    out_dir = Path(cfg["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for ep_dir in sorted(Path(args.episodes).iterdir()):
        clips_json = ep_dir / "clips.json"
        tr_json = ep_dir / "transcript.json"
        if not clips_json.exists():
            continue
        videos = list(ep_dir.glob("*.mp4"))
        if not videos:
            continue
        video = videos[0]
        clips = json.loads(clips_json.read_text())["clips"]
        transcript = json.loads(tr_json.read_text())

        for i, clip in enumerate(clips, 1):
            base = out_dir / f"{ep_dir.name}_clip{i:02d}"
            mp4_path = base.with_suffix(".mp4")
            srt_path = base.with_suffix(".srt")

            if not mp4_path.exists():
                print(f"  cutting {mp4_path.name}")
                cut_clip(video, clip["start"], clip["end"], mp4_path)
            if not srt_path.exists():
                words = list(words_in_window(transcript["segments"], clip["start"], clip["end"]))
                write_srt(words, clip["start"], srt_path)

            rows.append({
                "episode": ep_dir.name,
                "clip": i,
                "title": clip.get("title", ""),
                "hook": clip.get("hook", ""),
                "duration_s": round(clip["end"] - clip["start"], 1),
                "why_it_works": clip.get("why_it_works", ""),
                "broll_cues": "; ".join(
                    f"{c.get('phrase','')} -> {c.get('suggestion','')}"
                    for c in clip.get("broll_cues", [])
                ),
                "horizontal_mp4": str(mp4_path),
                "srt": str(srt_path),
            })

    if not rows:
        print("no clips to export — did 3_select_clips.py run?")
        return

    manifest = out_dir / "production_manifest.csv"
    with open(manifest, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {len(rows)} clips and manifest: {manifest}")


if __name__ == "__main__":
    main()
