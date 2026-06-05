from __future__ import annotations

import argparse
import json
from pathlib import Path

from .batch import run_batch


def parse_only(value: str) -> set[int] | None:
    if not value.strip():
        return None
    return {int(part.strip()) for part in value.split(",") if part.strip()}


def load_config(path: Path) -> dict[str, object]:
    if not path:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def path_setting(parser: argparse.ArgumentParser, args_value: Path | None, config: dict[str, object], key: str) -> Path:
    value = args_value or config.get(key)
    if not value:
        parser.error(f"Missing required path: --{key.replace('_', '-')} or config field '{key}'")
    return Path(value)


def main() -> None:
    parser = argparse.ArgumentParser(description="Crop regional GeoTIFFs into grouped PNG tiles.")
    parser.add_argument("--config", type=Path, help="Optional JSON config path.")
    parser.add_argument("--input-dir", type=Path)
    parser.add_argument("--estimate-csv", type=Path)
    parser.add_argument("--dbf-dir", type=Path)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--province-name")
    parser.add_argument("--tile-size", type=int)
    parser.add_argument("--only", default="", help="Comma-separated region ids, for example: 1,11,18")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--redo", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config) if args.config else {}
    run_batch(
        input_dir=path_setting(parser, args.input_dir, config, "input_dir"),
        estimate_csv=path_setting(parser, args.estimate_csv, config, "estimate_csv"),
        dbf_dir=path_setting(parser, args.dbf_dir, config, "dbf_dir"),
        output_root=path_setting(parser, args.output_root, config, "output_root"),
        province_name=args.province_name or str(config.get("province_name", "Region")),
        tile_size=args.tile_size or int(config.get("tile_size", 512)),
        only=parse_only(args.only),
        limit=args.limit,
        redo=args.redo,
    )


if __name__ == "__main__":
    main()
