"""
phash_dedupe.py — Perceptual-hash dedup pass for Taobao scrape JSON files.

Second-pass dedup AFTER num_iid/pic_url string dedup. Downloads each item's
pic_url, computes a pHash, and drops items whose image is visually
near-identical (hamming distance <= threshold) to an item already kept,
even though num_iid/pic_url strings differ (different seller/listing,
same stock photo).

Usage:
    python phash_dedupe.py <input.json> [--threshold 6] [--out <output.json>]

Keeps the FIRST occurrence (by original list order) of each visual cluster,
drops the rest. Writes a report line to stdout with counts, and (optionally)
a sidecar `<input>_phash_report.json` listing dropped items + their kept match.

Requires: pillow, imagehash  (pip install pillow imagehash)
"""
import json
import sys
import io
import argparse
import urllib.request


def load_items(path):
    data = json.load(open(path, encoding="utf-8"))
    return data, data["items"]


def fetch_hash(url, imagehash, Image, timeout=10):
    if not url:
        return None
    if url.startswith("//"):
        url = "https:" + url
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=timeout).read()
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    return imagehash.phash(img)


def dedupe(items, threshold=6, verbose=True):
    import imagehash
    from PIL import Image

    hashes = []          # list of (num_iid, phash)
    kept = []
    dropped = []          # (dropped_row, kept_row, distance)
    failed = []

    for i, r in enumerate(items):
        h = None
        try:
            h = fetch_hash(r.get("pic_url", ""), imagehash, Image)
        except Exception as e:
            failed.append((r.get("num_iid"), str(e)[:80]))

        if h is None:
            # Can't verify image -> keep it (don't penalize for network/image errors)
            kept.append(r)
            continue

        match = None
        for kept_iid, kept_hash in hashes:
            if h - kept_hash <= threshold:
                match = kept_iid
                dist = h - kept_hash
                break

        if match is not None:
            kept_row = next(x for x in kept if x["num_iid"] == match)
            dropped.append({"dropped_num_iid": r["num_iid"], "dropped_title": r.get("title", ""),
                             "kept_num_iid": match, "kept_title": kept_row.get("title", ""),
                             "distance": int(dist)})
        else:
            hashes.append((r["num_iid"], h))
            kept.append(r)

        if verbose and (i + 1) % 20 == 0:
            print(f"...processed {i+1}/{len(items)}", file=sys.stderr)

    return kept, dropped, failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--threshold", type=int, default=6,
                     help="pHash hamming distance <= this = treated as visual duplicate (default 6)")
    ap.add_argument("--out", default=None, help="Output JSON path (default: overwrite input)")
    ap.add_argument("--report", default=None, help="Optional path for dropped-items report JSON")
    args = ap.parse_args()

    data, items = load_items(args.input)
    print(f"Loaded {len(items)} items from {args.input}")

    kept, dropped, failed = dedupe(items, threshold=args.threshold)

    print(f"\nKept: {len(kept)}  Dropped (visual dup): {len(dropped)}  Hash-failed(kept anyway): {len(failed)}")
    for d in dropped:
        print(f"  DROP {d['dropped_num_iid']} (dist={d['distance']}) -> dup of {d['kept_num_iid']} "
              f"'{d['kept_title'][:30]}...'")

    data["items"] = kept
    out_path = args.out or args.input
    json.dump(data, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\nSaved deduped JSON ({len(kept)} items) -> {out_path}")

    if args.report:
        json.dump({"dropped": dropped, "failed": failed}, open(args.report, "w", encoding="utf-8"),
                   ensure_ascii=False, indent=2)
        print(f"Report saved -> {args.report}")


if __name__ == "__main__":
    main()
