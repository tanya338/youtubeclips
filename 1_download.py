"""Download podcast episodes with yt-dlp.

Idempotent: yt-dlp's --download-archive skips anything already pulled, so you
can re-run safely after adding new URLs to config.yaml.
"""
import argparse
import subprocess
from pathlib import Path

import yaml


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--out", default="./episodes")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))["youtube"]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    urls = list(cfg.get("urls") or [])
    if cfg.get("channel_or_playlist_url"):
        urls.append(cfg["channel_or_playlist_url"])
    if not urls:
        raise SystemExit("config.yaml: provide youtube.urls or youtube.channel_or_playlist_url")

    fmt = cfg.get("download_format", "bestvideo[height<=1080]+bestaudio/best")

    for url in urls:
        subprocess.run(
            [
                "yt-dlp",
                "-f", fmt,
                "--merge-output-format", "mp4",
                "--write-info-json",
                "--restrict-filenames",
                "-o", f"{out}/%(id)s/%(id)s.%(ext)s",
                "--download-archive", f"{out}/.archive.txt",
                url,
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
