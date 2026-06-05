from __future__ import annotations

import argparse
import json
from pathlib import Path

from .batch import run_batch


DEFAULT_INPUT_DIR = Path(r"E:\yanjiusheng\gansu_5m_whole_downloads")
DEFAULT_ESTIMATE_CSV = Path(r"E:\yanjiusheng\gansu_arcgis_ready\gansu_5m_county_estimate.csv")
DEFAULT_DBF_DIR = Path(r"E:\yanjiusheng\gansu_arcgis_ready\split_counties_fixed")
DEFAULT_OUTPUT_ROOT = Path(r"D:\clinic\gansu_512x512_by_city")


def parse_only(value: str) -> set[int] | None:
    if not value.strip():
        return None
    return {int(part.strip()) for part in value.split(",") if part.strip()}


def load_config(path: Path) -> dict[str, object]:
    if not path:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Crop Gansu county GeoTIFFs into city-grouped PNG tiles.")
    parser.add_argument("--config", type=Path, help="Optional JSON config path.")
    parser.add_argument("--input-dir", type=Path)
    parser.add_argument("--estimate-csv", type=Path)
    parser.add_argument("--dbf-dir", type=Path)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--tile-size", type=int)
    parser.add_argument("--only", default="", help="Comma-separated county ids, for example: 1,11,18")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--redo", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config) if args.config else {}
    run_batch(
        input_dir=args.input_dir or Path(config.get("input_dir", DEFAULT_INPUT_DIR)),
        estimate_csv=args.estimate_csv or Path(config.get("estimate_csv", DEFAULT_ESTIMATE_CSV)),
        dbf_dir=args.dbf_dir or Path(config.get("dbf_dir", DEFAULT_DBF_DIR)),
        output_root=args.output_root or Path(config.get("output_root", DEFAULT_OUTPUT_ROOT)),
        tile_size=args.tile_size or int(config.get("tile_size", 512)),
        only=parse_only(args.only),
        limit=args.limit,
        redo=args.redo,
    )


if __name__ == "__main__":
    main()
