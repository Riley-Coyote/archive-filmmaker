#!/usr/bin/env python3
"""Search the open libraries at once.

  python3 search.py "snow crystal" --kind video --sources all --limit 6 --out results.json
  python3 search.py "radiolaria" --kind image --sources commons,nga,met,si,wellcome --resolve
  python3 search.py "aurora" --kind video --sources svs,nasa,dvids

Prints a numbered list (the numbers are what fetch.py takes) and saves every record to --out.
Public domain and CC0 come first, then licences that ask for credit (BY), share-alike (BY-SA)
and non-commercial (NC). No-derivatives and all-rights-reserved items are hidden unless
--all-rights, because they can't be used. Libraries that need a key you haven't set are
skipped under "all" and named once. A library that fails is reported and the rest carry on.
"""
import argparse
import concurrent.futures as cf
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import afm_sources as S  # noqa: E402

MARK = {"pd": "PD ", "cc0": "CC0", "pd-claimed": "PD?", "by": "BY ", "by-sa": "SA ", "nc": "NC ",
        "nd": "ND ", "unclear": "?? ", "restricted": "NO "}
HIDDEN = ("nd", "restricted")


def mark(r):
    rt = r["rights"]
    m = MARK[rt["status"]]
    if rt.get("claimed"):
        m = m.strip() + "?"
    return f"{m:<4}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("--kind", default="any", choices=("any", "video", "image", "audio"))
    ap.add_argument("--sources", default="all", help="comma list of: " + ",".join(S.SOURCES))
    ap.add_argument("--limit", type=int, default=6, help="results per library")
    ap.add_argument("--resolve", action="store_true", help="also read each item's file list and item-level rights (slower)")
    ap.add_argument("--all-rights", action="store_true", help="show no-derivatives and all-rights-reserved items too")
    ap.add_argument("--ia-loose", action="store_true", help="Internet Archive: don't pre-filter to public-domain statements")
    ap.add_argument("--ia-everywhere", action="store_true",
                    help="Internet Archive films: search every upload marked public domain, not just the film collections")
    ap.add_argument("--out", default="results.json")
    a = ap.parse_args()

    srcs = S.SOURCES if a.sources == "all" else [s.strip() for s in a.sources.split(",") if s.strip()]
    bad = [s for s in srcs if s not in S.SOURCES]
    if bad:
        sys.exit(f"unknown source(s): {bad}; choose from {S.SOURCES}")
    if a.sources == "all":
        skipped = [f"{s} ({S.missing_key(s)})" for s in srcs if S.missing_key(s)]
        srcs = [s for s in srcs if not S.missing_key(s)]
        if skipped:
            print(f"(skipped, no key set: {', '.join(skipped)})", file=sys.stderr)

    def run(src):
        if src == "ia":
            recs = S.search_ia(a.query, kind=a.kind if a.kind != "any" else "video", limit=a.limit, strict=not a.ia_loose,
                               scope="marked" if a.ia_everywhere else "auto")
        else:
            recs = S.search(src, a.query, kind=a.kind, limit=a.limit)
        if a.resolve:
            done = []
            for r in recs:
                try:
                    done.append(S.resolve(r))
                except S.SourceError as e:
                    r["extra"]["resolve_error"] = str(e)
                    done.append(r)
            recs = done
        return recs

    results, errors = [], {}
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(run, s): s for s in srcs}
        for f in cf.as_completed(futs):
            s = futs[f]
            try:
                results.extend(f.result())
            except Exception as e:  # one library's failure shouldn't sink the search
                errors[s] = f"{type(e).__name__}: {e}"

    order = {s: i for i, s in enumerate(srcs)}
    results.sort(key=lambda r: (order[r["source"]], S.RANK.get(r["rights"]["status"], 9), S.needs_accept(r["rights"])))
    shown = [r for r in results if a.all_rights or r["rights"]["status"] not in HIDDEN]
    for i, r in enumerate(shown, 1):
        r["n"] = i
        dur = r["extra"].get("duration")
        dur = f" {float(dur):.0f}s" if dur else ""
        lic = r["rights"].get("licence")
        lic = f"  [{lic}]" if lic and r["rights"]["status"] not in ("pd", "cc0") else ""
        print(f"{i:>3}. [{r['source']:<9}] {r['kind']:<5} {mark(r)} "
              f"{(r['date'] or '')[:10]:<10} {r['title'][:70]}{dur}{lic}")
        print(f"       {r['page']}")
    hidden = len(results) - len(shown)
    if hidden:
        print(f"({hidden} no-derivatives or all-rights-reserved result(s) hidden; --all-rights shows them)")
    for s, e in errors.items():
        print(f"!! {S.NAMES[s]}: {e}", file=sys.stderr)
    if not shown and errors and os.path.exists(a.out):
        print(f"nothing found and {len(errors)} library error(s): kept the previous {a.out}")
        return
    with open(a.out, "w") as f:
        json.dump(shown, f, indent=1)
    print(f"saved {len(shown)} records to {a.out}.  PD/CC0 = free; BY = credit it; SA = credit it, and the film "
          f"takes the same licence; NC = not for promotion or paid work; a trailing ? = an uploader's claim "
          f"(look before using); ?? = unclear")


if __name__ == "__main__":
    main()
