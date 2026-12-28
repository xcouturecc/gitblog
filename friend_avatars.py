"""Build the approved directory and refresh its images independently of the site."""
import hashlib
import io
import json
from pathlib import Path
import re
import time
from urllib.request import urlopen

from PIL import Image, ImageOps

REFRESH_SECONDS = 30 * 86400
# These two links were entered by the owner on behalf of the bloggers.
MANUAL_ACCOUNTS = {"https://blog.yihong0618.me": 15976103, "https://mrasong.com": 1849527}


def fetch_avatar(uid):
    # Never follow a URL supplied in a comment.
    url = f"https://avatars.githubusercontent.com/u/{int(uid)}?v=4&s=144"
    with urlopen(url, timeout=10) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Oversized avatar")
    with Image.open(io.BytesIO(raw)) as image:
        if max(image.size) > 2048:
            raise ValueError("Oversized avatar dimensions")
        buf = io.BytesIO()
        ImageOps.fit(image.convert("RGBA"), (144, 144)).save(buf, "WEBP", quality=84)
        return buf.getvalue()


def avatar_file(data):
    return "friend." + hashlib.sha256(data).hexdigest()[:20] + ".webp"


def refresh_avatar(root, uid, old, now):
    filename = old.get("file", "")
    if re.fullmatch(r"friend\.[0-9a-f]{20}\.webp", filename):
        path = root / filename
        if not path.is_file() or avatar_file(path.read_bytes()) != filename:
            old = None
    else:
        old = None
    if old and now - old["checked"] < REFRESH_SECONDS:
        return old
    try:
        data = fetch_avatar(uid)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        print("Avatar refresh failed; retry on next sync:", type(error).__name__)
        return old
    filename = avatar_file(data)
    (root / filename).write_bytes(data)
    return {"file": filename, "checked": now}


def publish_friends(entries, root=Path("friends")):
    """Only reuse a trusted account's last good image, never one keyed by URL."""
    root.mkdir(parents=True, exist_ok=True)
    state = root / "checks.json"
    previous = json.loads(state.read_text()) if state.exists() else {}
    now = int(time.time())
    checks = {}
    rows = []
    for friend, uid in entries:
        key = str(uid)
        if uid and key not in checks:
            checks[key] = refresh_avatar(root, uid, previous.get(key, {}), now)
        record = checks.get(key)
        rows.append(dict(friend, avatar=record["file"] if record else None))

    def save(path, value):
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")

    save(state, {key: value for key, value in checks.items() if value})
    save(root / "index.json", {"version": 1, "friends": rows})
    active = {row["avatar"] for row in rows}
    for path in root.glob("friend.*.webp"):
        if re.fullmatch(r"friend\.[0-9a-f]{20}\.webp", path.name) and path.name not in active:
            path.unlink()
