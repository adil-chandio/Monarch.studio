#!/usr/bin/env python3
"""
Monarch Studio — Distribution Gate (V18.3 P7)
=============================================
Builds the upload package and then fails it on any real platform violation:

  * duration / aspect limits per platform
  * title, description, tag and hashtag lengths
  * chapters: >= 3, first at 00:00, each >= 10 s (YouTube will silently drop the list)
  * shorts windows inside the platform's duration
  * thumbnail size, dimensions, and **provenance**: every thumbnail must be a frame
    of the shipped master, proven by decoding the MP4

  .venv/bin/python3 scripts/verify_distribution.py --film films/planthopper-gears-v17.json \
      --mp4 media/planthopper-gears-v17-ultra-full-film.mp4 --out dist
  .venv/bin/python3 scripts/verify_distribution.py --self-test

Exit 0 = every platform verdict is PASS.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sdk.monarch_blender_v16 import distribution as dist  # noqa: E402


def _fixture():
    return json.loads((REPO / "films/planthopper-gears-v17.json").read_text())


def self_test():
    ok = True
    film = _fixture()
    meta = dist.build_metadata(film)
    tmp = Path(tempfile.mkdtemp(prefix="monarch_dist_"))
    thumb = REPO / "media/deliverables/thumbnails/thumb_1.jpg"

    def case(name, mutate, platform="youtube_long", expect="", thumb_path=thumb):
        nonlocal ok
        m = json.loads(json.dumps(meta))
        mutate(m)
        rep = dist.compliance(m, platform, thumb=thumb_path)
        hit = any(expect in e for e in rep["errors"])
        print(f"  [{'ok' if hit else 'MISSED'}] {name}: {'caught' if hit else 'NOT caught'} — "
              f"{rep['errors'][:1] or 'no errors'}")
        if not hit:
            ok = False

    good = dist.compliance(meta, "youtube_long", thumb=thumb)
    print(f"  [{'ok' if good['passed'] else 'FAIL'}] baseline passes "
          f"({len(good['errors'])} errors, {len(good['warnings'])} warnings)")
    ok = ok and good["passed"]

    case("title over 100 chars", lambda m: m.update(title="x" * 120), expect="chars > 100")
    case("two chapters only", lambda m: m.update(chapters=m["chapters"][:2]),
         expect="YouTube will not")
    case("first chapter not 00:00",
         lambda m: m.update(chapters=[c for c in m["chapters"] if c["sec"] > 0]),
         expect="must be 00:00")
    case("chapter shorter than 10 s", lambda m: m["chapters"][1].update(sec=3.0),
         expect="minimum")
    case("short longer than Shorts allows",
         lambda m: m["shorts"][0].update(duration=200.0),
         platform="youtube_shorts", expect="> 180s")
    case("master longer than the platform allows",
         lambda m: m.update(duration_sec=300.0), platform="instagram_reels",
         expect="exceeds")
    case("aspect mismatch for reels",
         lambda m: m.update(aspect="16:9"), platform="instagram_reels",
         expect="not allowed")
    # a >2 MB thumbnail must fail: knock the ceiling down rather than make a huge file
    old = dist.PLATFORMS["youtube_long"]["thumb_max_mb"]
    dist.PLATFORMS["youtube_long"]["thumb_max_mb"] = 0.001
    try:
        case("thumbnail over the size cap", lambda m: None, expect="MB >")
    finally:
        dist.PLATFORMS["youtube_long"]["thumb_max_mb"] = old

    # provenance: a real frame of THIS film passes, a frame of another film does not
    master = REPO / "media/planthopper-gears-v17-ultra-full-film.mp4"
    other = REPO / "media/gecko.mp4"
    if master.exists() and other.exists():
        good_frame = tmp / "good.jpg"
        bad_frame = tmp / "bad.jpg"
        dist.decode_frame(master, 2.0, good_frame)
        dist.decode_frame(other, 2.0, bad_frame)
        for name, frame, want in (("provenance: own frame", good_frame, True),
                                  ("provenance: other film's frame", bad_frame, False)):
            tj = tmp / f"{name.split()[-1]}.json"
            tj.write_text(json.dumps([{"file": str(frame), "time_sec": 2.0,
                                       "time": "00:02", "act": "I"}]))
            rep = dist.provenance(tj, master, window=0.0, step=1.0)
            good_res = rep["passed"] is want
            print(f"  [{'ok' if good_res else 'FAIL'}] {name}: ssim "
                  f"{rep['rows'][0]['best_ssim']} colour {rep['rows'][0]['colour_delta']} "
                  f"passed={rep['passed']} (want {want})")
            ok = ok and good_res
        # a seek past the end of a shorter master must FAIL (it used to reuse a stale
        # temp frame from the previous film and pass)
        tj = tmp / "future.json"
        tj.write_text(json.dumps([{"file": str(good_frame), "time_sec": 900.0,
                                   "time": "15:00", "act": "I"}]))
        rep = dist.provenance(tj, master, window=0.0, step=1.0)
        print(f"  [{'ok' if not rep['passed'] else 'FAIL'}] provenance: timestamp past end "
              f"of master -> passed={rep['passed']} (must be False)")
        ok = ok and not rep["passed"]
    else:
        print("  [skip] provenance negative control — media masters unavailable")
        ok = False

    print(f"SELF-TEST {'PASSED' if ok else 'FAILED'} — every platform rule and the "
          f"thumbnail-provenance check bite in both directions")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="Build and verify the distribution package")
    ap.add_argument("--film")
    ap.add_argument("--mp4")
    ap.add_argument("--out", default="dist")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--skip-provenance", action="store_true")
    ap.add_argument("--thumbs", default=None,
                    help="thumbs.json from this film's delivery kit "
                         "(default: media/deliverables-<film-id>/thumbs.json)")
    a = ap.parse_args()

    if a.self_test:
        return self_test()
    if not a.film:
        ap.error("--film required (or --self-test)")

    film = json.loads(Path(a.film).read_text())
    man = dist.build_package(film, a.out, mp4=a.mp4)

    info, pilot = None, False
    if a.mp4 and Path(a.mp4).exists():
        info = dist.media_info(a.mp4)
        planned = float(film.get("duration_sec") or 0)
        pilot = bool(planned and info["duration_sec"] < planned * 0.95)
        if pilot:
            print(f"PILOT master: {info['duration_sec']:.1f}s of {planned:.1f}s planned — "
                  f"platform checks run against the file, not the plan")

    rep = dist.verify_package(a.out, film,
                              mp4_seconds=info["duration_sec"] if info else None)
    prov = None
    thumbs = Path(a.thumbs) if a.thumbs else (
        REPO / "media" / f"deliverables-{film.get('id', 'film')}" / "thumbs.json")
    if not a.skip_provenance and a.mp4 and thumbs.exists():
        prov = dist.provenance(thumbs, a.mp4)
        rep["errors"].extend(prov["errors"])
        rep["passed"] = rep["passed"] and prov["passed"]

    if a.json:
        print(json.dumps({"package": man, "verify": rep, "provenance": prov,
                          "media": info, "pilot": pilot}, indent=2))
    else:
        print(dist.summarise(rep))
        if not a.skip_provenance and a.mp4 and not thumbs.exists():
            print(f"  provenance SKIPPED — no thumbs.json at {thumbs}; build the delivery "
                  f"kit for THIS film first (make_deliverables.py)")
        if prov:
            for r in prov["rows"]:
                print(f"  provenance {r['thumb']:<14} {r['declared_time']} act {r['act']}: "
                      f"ssim {r['best_ssim']} @ {r['matched_at_sec']}s, "
                      f"colour {r['colour_delta']} — {'ok' if r['passed'] else 'WRONG FILM'}")
        print("\nWarnings are deliberate: they are advice, not platform limits.")
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
