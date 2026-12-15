"""Search several story leads together and write a shortlist compatible with fetch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

import afm_sources as S
from search import mark, HIDDEN

DEFAULTS = {"video":"ia,nasa,svs,loc", "image":"nasa,met,aic,cma", "audio":"loc,ia,nasa,openverse"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("leads", nargs="+")
    ap.add_argument("--kind", choices=list(DEFAULTS), default="video")
    ap.add_argument("--sources")
    ap.add_argument("--limit", type=int, default=4)
    ap.add_argument("--commercial", action="store_true")
    ap.add_argument("--out", default="leads.json")
    a = ap.parse_args()
    sources = list(S.SOURCES) if a.sources == "all" else (a.sources or DEFAULTS[a.kind]).split(",")
    if set(sources) - set(S.SOURCES) or not 1 <= a.limit <= 25:
        ap.error("Use known source names and a limit of 1–25.")
    if not 1 <= len(a.leads) <= 6:
        ap.error("Try up to six related searches at once.")
    def gather(source):
        hits = []
        if S.missing_key(source) or a.kind not in S.OFFERS[source]:
            return hits
        for q in dict.fromkeys(a.leads):
            try:
                records = S.search(source, q, kind=a.kind, limit=a.limit)
            except Exception as e:
                print(f"Skipped {source} ({type(e).__name__}).", file=sys.stderr)
                break
            for r in records:
                status = r["rights"]["status"]
                if status in HIDDEN or (a.commercial and status == "nc"):
                    continue
                hits.append((q, r))
        return hits
    pool = {}
    with ThreadPoolExecutor(max_workers=4) as agents:
        for hits in agents.map(gather, sources):
            for q, record in hits:
                key = (record["source"], record["id"])
                entry = pool.setdefault(key, record)
                if q not in entry.setdefault("leads", []):
                    entry["leads"].append(q)
    def score(r):
        status = r["rights"]["status"]
        return (S.needs_accept(r["rights"]) or status == "unclear", -len(r["leads"]), S.RANK.get(status, 9))
    ranked = sorted(pool.values(), key=score)
    for i, r in enumerate(ranked, 1):
        r["n"] = i
        print(f"{i:3d} {mark(r)} {r['source']} {r.get('date') or ''} {r['title']}  [{', '.join(r['leads'])}]")
        print("    ", r["page"])
    Path(a.out).write_text(json.dumps(ranked, indent=1), encoding="utf-8")
    if not ranked:
        sys.exit("No candidates. Change the phrase or library. The results file is empty.")
    print(f"{len(ranked)} leads in {a.out}. Check each chosen item before using it.")


if __name__ == "__main__":
    main()
