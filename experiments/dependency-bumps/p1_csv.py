# P1. Hypothesis: CsvSourceStore's frame (pl.DataFrame of six columns built
# from dict.get(..., "")) serializes byte-identically with write_csv() on
# polars 1.41.0 and 2.1.0, and pl.read_csv reads it back to equal rows.
# Falsifier: any byte difference, a constructor error on one version only,
# or a different read-back. Offline; deterministic; no seed.
import hashlib, io, json, polars as pl
cases = {
  "plain": [{"id": "1", "title": "A", "url": "https://x", "notes": "n", "provider": "exa", "score": 0.5}],
  "missing": [{"id": "2"}],
  "tricky": [{"id": "3", "title": 'he said "hi", ok', "url": "https://x/?a=1,2", "notes": "line1\nline2", "provider": "", "score": ""}],
  "unicode": [{"id": "4", "title": "naïve — 量子", "notes": "  padded  ", "score": 1}],
  "mixed_scores": [{"id": "5", "score": 0.25}, {"id": "6", "score": ""}],
}
for name, sources in cases.items():
    try:
        frame = pl.DataFrame({k: [e.get(k, "") for e in sources] for k in ("id","title","url","notes","provider","score")})
        text = frame.write_csv()
        back = pl.read_csv(io.StringIO(text)).to_dicts()
        print(name, hashlib.sha256(text.encode()).hexdigest()[:12], json.dumps(back, default=str, ensure_ascii=False)[:160])
    except Exception as exc:
        print(name, "ERROR", type(exc).__name__, str(exc)[:120])
