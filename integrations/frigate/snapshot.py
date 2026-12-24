"""Fetch Frigate event snapshots with local provenance sidecars."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Frigate redirects are disabled. Use the final server URL.")


def validate_base(url: str, allow_http: bool = False) -> str:
    parts = urlsplit(url)
    if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("Use a Frigate base URL without credentials, query or fragment.")
    if parts.scheme != "https" and not (parts.scheme == "http" and allow_http):
        raise ValueError("HTTPS is required unless --allow-http is explicitly set.")
    return url.rstrip("/")


def event_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value):
        raise ValueError("Invalid Frigate event ID.")
    return value


def provenance(event: dict, image: bytes) -> dict:
    data = event.get("data") or {}
    if not isinstance(data, dict):
        data = {}
    return {
        "source": "Frigate",
        "event_id": event_id(event["id"]),
        "camera": event.get("camera"),
        "label": event.get("label"),
        "sub_label": event.get("sub_label"),
        "zones": event.get("zones") or [],
        "start_time": event.get("start_time"),
        "end_time": event.get("end_time"),
        "attributes": data.get("attributes") or [],
        "score": data.get("score"),
        "top_score": data.get("top_score"),
        "snapshot_frame_time": data.get("snapshot_frame_time"),
        "sha256": hashlib.sha256(image).hexdigest(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


class FrigateClient:
    def __init__(self, base: str, token: str = "", allow_http: bool = False):
        self.base = validate_base(base, allow_http)
        if token and self.base.startswith("http://"):
            raise ValueError("Refusing to send a Frigate token over HTTP.")
        if any(c in token for c in "\r\n;"):
            raise ValueError("Invalid Frigate token.")
        self.token = token
        self.opener = build_opener(NoRedirect())

    def get(self, path: str, limit: int) -> tuple[bytes, str]:
        headers = {"Accept": "application/json, image/jpeg"}
        if self.token:
            headers["Cookie"] = "frigate_token=" + self.token
        request = Request(self.base + path, headers=headers)
        with self.opener.open(request, timeout=15) as response:
            body = response.read(limit + 1)
            if len(body) > limit:
                raise ValueError("Frigate response exceeded the size limit.")
            return body, response.headers.get_content_type()

    def get_json(self, path: str):
        body, content_type = self.get(path, 2 * 1024 * 1024)
        if content_type != "application/json":
            raise ValueError("Expected JSON from Frigate.")
        return json.loads(body)

    def latest(self, count: int, camera: str | None = None) -> list[str]:
        params = {"limit": "100"}
        if camera:
            params["camera"] = camera
        events = self.get_json("/api/events?" + urlencode(params))
        if not isinstance(events, list):
            raise ValueError("Expected a Frigate event list.")
        return [event_id(e["id"]) for e in events if e.get("has_snapshot")][:count]

    def snapshot(self, identifier: str, bbox: bool = False, timestamp: bool = False):
        identifier = event_id(identifier)
        event = self.get_json("/api/events/" + identifier)
        if not isinstance(event, dict) or event.get("id") != identifier or not event.get("has_snapshot"):
            raise ValueError("Event has no available snapshot.")
        query = urlencode({"bbox": int(bbox), "timestamp": int(timestamp)})
        image, content_type = self.get("/api/events/" + identifier + "/snapshot.jpg?" + query,
                                       10 * 1024 * 1024)
        if content_type != "image/jpeg" or not image.startswith(b"\xff\xd8"):
            raise ValueError("Frigate did not return a JPEG snapshot.")
        metadata = provenance(event, image)
        metadata["source_url"] = self.base
        metadata["snapshot_options"] = {"bbox": bbox, "timestamp": timestamp}
        return image, metadata


def save_snapshot(folder: Path, image: bytes, metadata: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    stem = event_id(metadata["event_id"])
    image_path = folder / (stem + ".jpg")
    metadata_path = folder / (stem + ".json")
    if image_path.exists() or metadata_path.exists():
        raise FileExistsError("Snapshot or sidecar already exists for this event.")
    with image_path.open("xb") as output:
        output.write(image)
    with metadata_path.open("x", encoding="utf-8") as output:
        json.dump(metadata, output, indent=2, ensure_ascii=True)
        output.write("\n")
    print(f"Saved {image_path} and {metadata_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.environ.get("FRIGATE_URL"),
                        help="Frigate base URL, or set FRIGATE_URL.")
    parser.add_argument("--allow-http", action="store_true",
                        help="Allow plain HTTP. Use only on a trusted network.")
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--event", help="Specific Frigate event ID.")
    choice.add_argument("--latest", type=int, help="Fetch up to this many recent snapshots (1-20).")
    parser.add_argument("--camera", help="Filter --latest by camera name.")
    parser.add_argument("--bbox", action="store_true", help="Include the detection box.")
    parser.add_argument("--timestamp", action="store_true", help="Include the timestamp.")
    parser.add_argument("--output-dir", type=Path, default=Path("frigate-snapshots"))
    args = parser.parse_args()
    if not args.url:
        parser.error("--url or FRIGATE_URL is required.")
    if args.latest is not None and not 1 <= args.latest <= 20:
        parser.error("--latest must be between 1 and 20.")
    if args.camera and args.event:
        parser.error("--camera applies only to --latest.")
    try:
        client = FrigateClient(args.url, os.environ.get("FRIGATE_TOKEN", ""), args.allow_http)
        ids = [event_id(args.event)] if args.event else client.latest(args.latest, args.camera)
        if not ids:
            print("No recent events with snapshots found.")
            return 0
        for identifier in ids:
            image, metadata = client.snapshot(identifier, args.bbox, args.timestamp)
            save_snapshot(args.output_dir, image, metadata)
        return 0
    except (ValueError, OSError, HTTPError, URLError, KeyError) as exc:
        print(f"Snapshot retrieval stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
