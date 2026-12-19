"""Time a repeat classification on cached photo data, without scanning or decoding.

python tests/perf/bench_classify.py --files 50000 --burst 10
python tests/perf/bench_classify.py --files 10000 --burst 1000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import random
import sys
import tempfile
import time
from pathlib import Path

from framesift.engine.catalog import Catalog
from framesift.engine.classify import classify
from framesift.engine.config import ClassifyConfig, Roots


def populate(catalog: Catalog, count: int, burst: int) -> None:
    """Space bursts an hour apart. Each spans less than a minute."""
    stamp = "2026-01-01T10:00:00Z"
    ids = range(1, count + 1)

    def files():
        for i in ids:
            folder, stem = f"camera/{i // 500:05}", f"IMG_{i:07}"
            yield (
                i,
                f"{folder}/{stem}.jpg",
                folder,
                stem + ".jpg",
                stem,
                2_000_000 + i,
                i,
                i,
                stamp,
                stamp,
            )

    def measurements():
        rng = random.Random(458)
        phash = 0
        for i in ids:
            # One close pair per ten records, with signed SQLite pHashes.
            phash = phash ^ 3 if i % 10 == 2 else rng.randrange(-(1 << 63), 1 << 63)
            yield i, 2_000_000 + i, i, phash, 80 + i % 7, stamp

    catalog.executemany(
        "INSERT INTO files(id,root,rel_path,dir_path,name,stem,ext,kind,size,mtime_ns,item_id,first_seen,last_seen) "
        "VALUES(?,'source',?,?,?,?,'jpg','photo',?,?,?,?,?)",
        files(),
    )
    catalog.execute(
        "INSERT INTO file_meta(file_id,size,mtime_ns,format,width,height,orientation,make,model,date_taken,"
        "date_taken_ts,date_source,camera_known,structure_ok,extractor,extracted_at) "
        "SELECT id,size,mtime_ns,'jpeg',4032,3024,1,'Camera','Demo',?,"
        "1600000000 + (id-1)/? * 3600 + (id-1)%? * 60/?, 'exif',1,1,'bench',? FROM files",
        (stamp, burst, burst, burst, stamp),
    )
    catalog.executemany(
        "INSERT INTO file_analysis(file_id,size,mtime_ns,phash,sharpness,brightness,dark_p99,phash_source,analyzed_at) "
        "VALUES(?,?,?,?,?,0.52,0.96,'demo',?)",
        measurements(),
    )
    catalog.commit()


def peak_mib() -> float:
    if sys.platform == "win32":
        import psutil

        return psutil.Process().memory_info().peak_wset / 2**20
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        2**20 if sys.platform == "darwin" else 1024
    )


def measure(roots: Roots, burst: int) -> None:
    with Catalog.open(roots.review, create=False, network=False) as catalog:
        start = time.perf_counter()
        stats = classify(catalog, roots, ClassifyConfig(), run_id=1, workers=1)
        elapsed = time.perf_counter() - start
        peak = peak_mib()
        assert not (stats.partial_hashed or stats.full_hashed or stats.analyzed or stats.cancelled)
        digest = hashlib.sha256()
        for row in catalog.execute(
            "SELECT run_id,file_id,category,confidence,reason_key,reason_params,group_id,is_keeper,also "
            "FROM candidates ORDER BY file_id"
        ):
            digest.update(json.dumps(tuple(row)).encode())
        print(
            json.dumps(
                {
                    "files": stats.files,
                    "burst": burst,
                    "seconds": elapsed,
                    "peak_mib": peak,
                    "candidates": stats.candidates,
                    "sha256": digest.hexdigest(),
                }
            )
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--files", type=int, default=50_000)
    parser.add_argument("--burst", type=int, default=10)
    args = parser.parse_args()
    if min(args.files, args.burst) < 1:
        parser.error("--files and --burst must be positive")
    with tempfile.TemporaryDirectory(prefix="framesift-classify-") as tmp:
        roots = Roots.for_source(Path(tmp))
        with Catalog.open(roots.review, network=False) as catalog:
            populate(catalog, args.files, args.burst)
        # A fresh process keeps the catalog generator out of the memory measurement.
        worker = multiprocessing.get_context("spawn").Process(
            target=measure, args=(roots, args.burst)
        )
        worker.start()
        worker.join()
        if worker.exitcode:
            raise SystemExit(worker.exitcode)


if __name__ == "__main__":
    main()
