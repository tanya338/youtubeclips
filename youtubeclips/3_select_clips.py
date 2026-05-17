"""Use Claude to score the transcript and return the top-N clippable moments.

Output per episode: clips.json with start/end (in seconds), title, hook,
why_it_works, and broll_cues. Cached.
"""
import argparse
import json
import os
import re
from pathlib import Path

import yaml
from anthropic import Anthropic


PROMPT = """You are a short-form video editor scoring podcast moments for YouTube Shorts.

RUBRIC
{rubric}

CONSTRAINTS
- Each clip must be between {min_s} and {max_s} seconds long.
- Use the segment timestamps below (start/end in seconds).
- Snap boundaries to natural sentence starts/ends. Never start or end mid-thought.
- Return the top {n} clips, ranked best first.

For each clip, return:
  - start: float, seconds into the episode
  - end: float, seconds into the episode
  - title: string, <=60 chars, written like a Shorts hook
  - hook: the first ~8 spoken words of the clip
  - why_it_works: one sentence
  - broll_cues: list of {{phrase, suggestion}} flagging moments where a visual
    would land hard. Empty list is fine for talking-head-only clips.

Output STRICT JSON, no prose, no markdown fences:
{{"clips": [ {{...}}, {{...}}, ... ]}}

TRANSCRIPT (one line per segment: start_s | end_s | text)
{transcript}
"""


def format_transcript(segments) -> str:
    return "\n".join(
        f"{s['start']:.1f} | {s['end']:.1f} | {s['text'].strip()}"
        for s in segments
    )


def extract_json(text: str) -> dict:
    # Tolerate stray prose or markdown fences around the JSON.
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"no JSON object in model output:\n{text[:500]}")
    return json.loads(text[start : end + 1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--episodes", default="./episodes")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))["clip_selection"]
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("set ANTHROPIC_API_KEY env var")
    client = Anthropic()

    for ep_dir in sorted(Path(args.episodes).iterdir()):
        tr = ep_dir / "transcript.json"
        out = ep_dir / "clips.json"
        if not tr.exists() or out.exists():
            continue

        data = json.loads(tr.read_text())
        prompt = PROMPT.format(
            rubric=cfg["rubric"].strip(),
            min_s=cfg["min_clip_seconds"],
            max_s=cfg["max_clip_seconds"],
            n=cfg["clips_per_episode"],
            transcript=format_transcript(data["segments"]),
        )

        print(f"  selecting clips for {ep_dir.name} ...")
        msg = client.messages.create(
            model=cfg["anthropic_model"],
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )
        clips = extract_json(msg.content[0].text)
        out.write_text(json.dumps(clips, indent=2))
        print(f"    -> {len(clips['clips'])} clips")


if __name__ == "__main__":
    main()
