"""Raise each game's minVersion to the version that is live on the App Store.

Rule (Eren): every new release must be a required update. Runs on a schedule;
a version counts only after it has been live for GRACE_HOURS, so every
regional store already offers it. minVersion is never lowered.
"""
import json, os, sys, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GRACE_HOURS = 6


def vkey(v):
    return [int(p) if p.isdigit() else 0 for p in str(v).split(".")] + [0] * 3


def lookup(app_id):
    for country in ("us", "tr"):
        url = f"https://itunes.apple.com/lookup?id={app_id}&country={country}"
        with urllib.request.urlopen(url, timeout=30) as r:
            res = json.load(r).get("results") or []
        if res:
            return res[0]
    return None


def main():
    cfg = json.load(open(os.path.join(ROOT, ".github/scripts/min-version.json")))
    changed = []
    for app in cfg["apps"]:
        path = os.path.join(ROOT, app["file"])
        store_url = f"https://apps.apple.com/app/id{app['appId']}"
        try:
            info = lookup(app["appId"])
        except Exception as e:
            print(f"{app['name']}: lookup failed ({e}), skipped")
            continue
        if not info:
            print(f"{app['name']}: not live yet, skipped")
            continue
        live = info["version"]
        released = datetime.fromisoformat(info["currentVersionReleaseDate"].replace("Z", "+00:00"))
        if datetime.now(timezone.utc) - released < timedelta(hours=GRACE_HOURS):
            print(f"{app['name']}: {live} live for < {GRACE_HOURS}h, waiting")
            continue
        data = json.load(open(path)) if os.path.exists(path) else {}
        cur = data.get("minVersion", "0")
        new = dict(data)
        if vkey(live) > vkey(cur):
            new["minVersion"] = live
        if not new.get("storeUrl"):
            new["storeUrl"] = store_url
        new.setdefault("minVersion", live)
        if new != data:
            with open(path, "w") as f:
                json.dump(new, f)
                f.write("\n")
            changed.append(f"{app['name']} {cur} -> {new['minVersion']}")
            print(f"{app['name']}: updated {data} -> {new}")
        else:
            print(f"{app['name']}: ok (min {cur}, live {live})")
    if changed:
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.write("msg=Require latest App Store version: " + "; ".join(changed) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
