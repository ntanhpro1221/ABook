"""Rebuild a private punctuation export from its frozen source manifest; no prose in logs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from abook.readaloud.studio_tn import reading_punctuation
from scripts.private_test_inputs import corpus_root, input_path, file_sha256, is_public_path


def rebuild(manifest: Path, output: Path) -> int:
    """Manifest pins source bytes/order and the historical row count, never discovery."""
    if is_public_path(output):
        raise ValueError("Private export must stay outside the public checkout")
    if not manifest.is_file():
        raise ValueError(f"Frozen private source manifest missing: {manifest}; restore from private backup")
    plan = json.loads(manifest.read_text(encoding="utf-8"))
    if plan["rows"] != 691890:
        raise ValueError("Frozen source manifest must preserve the 691890-row contract")
    sources = []
    for row in plan["files"]:
        path = manifest.parent / row["path"]
        if not path.is_file() or file_sha256(path) != row["sha256"]:
            raise ValueError(f"Frozen private source absent or SHA-256 differs: {path}")
        sources.append(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_suffix(output.suffix + ".part")
    count = 0
    try:
        with staging.open("w", encoding="utf-8", newline="") as handle:
            for path in sources:
                for line in path.read_text(encoding="utf-8-sig").splitlines():
                    handle.write(json.dumps([line, reading_punctuation(line)[0]], ensure_ascii=False) + "\n")
                    count += 1
        if count != plan["rows"]:
            raise ValueError(f"Frozen source rows={count}, required={plan['rows']}; restore the original manifest and sources")
        if plan.get("export_sha256") and file_sha256(staging) != plan["export_sha256"]:
            raise ValueError("Private export SHA-256 differs from frozen manifest")
        staging.replace(output)
    finally:
        staging.unlink(missing_ok=True)
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=corpus_root() / "reading_parity/sources.json")
    parser.add_argument("--output", type=Path, default=input_path("ABOOK_READING_PARITY"))
    args = parser.parse_args()
    try:
        count = rebuild(args.manifest, args.output)
    except (OSError, ValueError, KeyError) as exc:
        # Do not include JSON parser errors, which may include payload excerpts.
        print(f"Private punctuation rebuild failed ({type(exc).__name__}); restore frozen manifest/sources; see docs/RELEASING.md", file=sys.stderr)
        return 1
    print(f"rows={count} sha256={file_sha256(args.output)} path={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
