"""Transcribe each downloaded episode with faster-whisper.

Emits transcript.json per episode with word-level timestamps. Cached: skips
episodes that already have a transcript.json.
"""
import argparse
import json
from pathlib import Path

import yaml
from faster_whisper import WhisperModel


def transcribe(model: WhisperModel, video_path: Path, out_path: Path) -> None:
    segments, info = model.transcribe(
        str(video_path),
        word_timestamps=True,
        vad_filter=True,
    )
    data = {
        "language": info.language,
        "duration": info.duration,
        "segments": [
            {
                "id": s.id,
                "start": s.start,
                "end": s.end,
                "text": s.text,
                "words": [
                    {
                        "start": w.start,
                        "end": w.end,
                        "word": w.word,
                        "probability": w.probability,
                    }
                    for w in (s.words or [])
                ],
            }
            for s in segments
        ],
    }
    out_path.write_text(json.dumps(data, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--episodes", default="./episodes")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))["transcription"]

    print(f"loading whisper model: {cfg['model']} ({cfg.get('device', 'auto')})")
    model = WhisperModel(
        cfg["model"],
        device=cfg.get("device", "auto"),
        compute_type=cfg.get("compute_type", "auto"),
    )

    for ep_dir in sorted(Path(args.episodes).iterdir()):
        if not ep_dir.is_dir():
            continue
        videos = list(ep_dir.glob("*.mp4"))
        if not videos:
            continue
        out = ep_dir / "transcript.json"
        if out.exists():
            print(f"  skip {ep_dir.name} (cached)")
            continue
        print(f"  transcribing {ep_dir.name} ...")
        transcribe(model, videos[0], out)


if __name__ == "__main__":
    main()
