"""Upload finished vertical clips to YouTube as unlisted drafts.

Workflow:
  1. After CapCut export, save each vertical mp4 to clips/vertical/ using the
     same basename as the horizontal source (e.g. abc123_clip01.mp4).
  2. Run this script. It reads production_manifest.csv, matches each row to a
     vertical export by basename, and uploads with title/description pre-filled.

First run pops a browser OAuth consent screen. After that the refresh token
is cached in .yt_token.json and you can re-run unattended.
"""
import argparse
import csv
from pathlib import Path

import yaml
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def get_youtube_client(client_secrets: Path, token_path: Path):
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds)


def upload_short(
    youtube, video_path: Path, title: str, description: str, tags: list, privacy: str = "unlisted"
):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags,
            "categoryId": "22",  # People & Blogs — typical for podcast clips
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"    upload {int(status.progress() * 100)}%")
    return response


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--manifest", default="./clips/production_manifest.csv")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))["youtube_upload"]
    vertical_dir = Path(cfg["vertical_dir"])
    upload_log = Path(cfg.get("upload_log", "./clips/.uploaded.txt"))
    uploaded = set(upload_log.read_text().splitlines()) if upload_log.exists() else set()

    yt = get_youtube_client(Path(cfg["client_secrets"]), Path(cfg["token_file"]))

    with open(args.manifest) as f:
        rows = list(csv.DictReader(f))

    found = 0
    for row in rows:
        basename = Path(row["horizontal_mp4"]).stem  # e.g. abc123_clip01
        vert = vertical_dir / f"{basename}.mp4"
        if not vert.exists():
            continue
        found += 1
        if basename in uploaded:
            print(f"  skip {basename} (already uploaded)")
            continue

        title = row.get("title") or basename
        description = (
            f"{row.get('hook','')}\n\n"
            f"{row.get('why_it_works','')}\n\n"
            f"From episode: {row['episode']}\n\n"
            f"#Shorts"
        )
        tags = [t.strip() for t in cfg.get("tags", "").split(",") if t.strip()]

        print(f"uploading {basename}: {title!r}")
        resp = upload_short(yt, vert, title, description, tags, privacy=cfg.get("privacy", "unlisted"))
        vid_id = resp.get("id")
        print(f"  -> https://youtu.be/{vid_id}")

        with open(upload_log, "a") as f:
            f.write(basename + "\n")

    if found == 0:
        print(f"no vertical exports found in {vertical_dir} — did you save CapCut renders there?")


if __name__ == "__main__":
    main()
