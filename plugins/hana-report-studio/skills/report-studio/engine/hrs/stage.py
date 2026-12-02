"""Staging: datasets are written to disk as numbered chunk files (Parquet if pyarrow is
installed, else gzip CSV). Every later step (Excel, aggregation) streams them back,
so memory use stays flat whatever the row count."""
import glob
import json
import os
import shutil
import time

import pandas as pd

from .sources import Source

try:
    import pyarrow  # noqa: F401
    FORMAT = "parquet"
except ImportError:  # pragma: no cover
    FORMAT = "csv.gz"


def stage_dir(spec, name):
    from .spec import resolve
    return os.path.join(resolve(spec, spec["outputs"]["data_dir"]), name)


def _write_part(df, path):
    if FORMAT == "parquet":
        # object columns with mixed types break parquet -> stringify them
        for c in df.columns:
            if df[c].dtype == object:
                df[c] = df[c].map(lambda v: v if v is None or isinstance(v, str) else str(v))
        df.to_parquet(path, index=False)
    else:
        df.to_csv(path, index=False, compression="gzip")


def read_manifest(spec, name):
    p = os.path.join(stage_dir(spec, name), "_manifest.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def iter_staged(spec, name, columns=None):
    """Yield staged chunks for a dataset. Date columns are restored for CSV staging."""
    man = read_manifest(spec, name)
    if man is None:
        raise RuntimeError(f"Dataset '{name}' has not been extracted yet (run extract/refresh).")
    d = stage_dir(spec, name)
    dates = [c for c, t in man["dtypes"].items() if t.startswith("datetime")]
    for f in sorted(glob.glob(os.path.join(d, "part-*"))):
        if f.endswith(".parquet"):
            df = pd.read_parquet(f, columns=columns)
        else:
            use = columns
            df = pd.read_csv(f, usecols=use, low_memory=False)
            for c in dates:
                if c in df.columns:
                    df[c] = pd.to_datetime(df[c], errors="coerce")
        yield df


def extract_dataset(spec, src, ds, log):
    """Stream one dataset from the source into a fresh staging folder (atomic swap)."""
    final = stage_dir(spec, ds["name"])
    tmp = final + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    t0 = time.time()
    rows, n, dtypes, cols = 0, 0, {}, None
    cap = ds.get("max_rows")
    for chunk in src.chunks(ds):
        if cap and rows + len(chunk) > cap:
            chunk = chunk.iloc[: cap - rows]
        if cols is None:
            cols = list(chunk.columns)
        n += 1
        _write_part(chunk, os.path.join(tmp, f"part-{n:05d}.{FORMAT}"))
        rows += len(chunk)
        for c in chunk.columns:
            if c not in dtypes or dtypes[c] == "object":
                dtypes[c] = str(chunk[c].dtype)
        if n % 10 == 0:
            log(f"  {ds['name']}: {rows:,} rows streamed...")
        if cap and rows >= cap:
            log(f"  {ds['name']}: stopped at max_rows={cap:,}")
            break
    man = {
        "dataset": ds["name"], "rows": rows, "parts": n, "columns": cols or [],
        "dtypes": dtypes, "format": FORMAT, "seconds": round(time.time() - t0, 2),
        "extracted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(os.path.join(tmp, "_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(man, fh, indent=2)
    shutil.rmtree(final, ignore_errors=True)
    os.replace(tmp, final)
    return man


def extract_all(spec, log, only=None):
    results = {}
    with Source(spec) as src:
        for ds in spec["datasets"]:
            if only and ds["name"] not in only:
                continue
            log(f"Extracting {ds['name']} ...")
            man = extract_dataset(spec, src, ds, log)
            log(f"  {ds['name']}: {man['rows']:,} rows, {len(man['columns'])} columns in {man['seconds']}s")
            results[ds["name"]] = man
    return results
