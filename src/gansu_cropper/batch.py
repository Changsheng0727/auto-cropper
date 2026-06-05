from __future__ import annotations

import csv
import json
import shutil
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .dbf import load_city_map
from .tile_splitter import split_tiff_to_png


@dataclass(frozen=True)
class CountyTask:
    county_id: int
    city: str
    county: str
    ascii_name: str
    tile_count: int


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def safe_name(name: str) -> str:
    bad = '<>:"/\\|?*'
    cleaned = "".join("_" if char in bad else char for char in name)
    return cleaned.strip().rstrip(".") or "unknown"


def load_counties(estimate_csv: Path, dbf_dir: Path) -> list[CountyTask]:
    city_map = load_city_map(dbf_dir)
    counties: list[CountyTask] = []
    with estimate_csv.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            county_id = int(row["id"])
            city_info = city_map.get(county_id, {})
            counties.append(
                CountyTask(
                    county_id=county_id,
                    city=city_info.get("city", "未分组"),
                    county=row["county"],
                    ascii_name=row["ascii"],
                    tile_count=int(row["tile_count"]),
                )
            )
    return sorted(counties, key=lambda item: item.county_id)


def count_pngs(folder: Path) -> int:
    if not folder.exists():
        return 0
    return sum(1 for _ in folder.glob("*.png"))


def already_done(output_folder: Path) -> bool:
    return (output_folder / "tiles_manifest.json").exists() and count_pngs(output_folder) > 0


def append_status(status_csv: Path, row: dict[str, object]) -> None:
    status_csv.parent.mkdir(parents=True, exist_ok=True)
    exists = status_csv.exists()
    fields = [
        "time",
        "id",
        "city",
        "county",
        "ascii",
        "status",
        "png_count",
        "input_tiff",
        "output_folder",
        "message",
        "elapsed_sec",
    ]
    with status_csv.open("a", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def run_batch(
    input_dir: Path,
    estimate_csv: Path,
    dbf_dir: Path,
    output_root: Path,
    province_name: str = "Region",
    tile_size: int = 512,
    only: set[int] | None = None,
    limit: int = 0,
    redo: bool = False,
) -> dict[str, object]:
    output_root.mkdir(parents=True, exist_ok=True)
    logs_dir = output_root / "_logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    status_csv = output_root / "batch_crop_status.csv"
    summary_json = output_root / "batch_crop_summary.json"
    tasks = load_counties(estimate_csv, dbf_dir)
    if only:
        tasks = [item for item in tasks if item.county_id in only]
    if limit > 0:
        tasks = tasks[:limit]

    print(f"[{now_text()}] Start batch: {len(tasks)} counties")
    print(f"[{now_text()}] Input: {input_dir}")
    print(f"[{now_text()}] Output: {output_root}")

    results: list[dict[str, object]] = []
    batch_start = time.time()
    for index, task in enumerate(tasks, start=1):
        start = time.time()
        input_tiff = input_dir / f"{task.ascii_name}_5m_clipped.tif"
        output_folder = output_root / safe_name(task.city) / f"{task.county_id:03d}_{safe_name(task.county)}"

        print(f"[{now_text()}] [{index}/{len(tasks)}] {task.city} / {task.county}: start")
        status = "done"
        message = ""
        try:
            if not input_tiff.exists():
                raise FileNotFoundError(str(input_tiff))
            if already_done(output_folder) and not redo:
                status = "skipped"
                message = "manifest exists"
                print(f"[{now_text()}] [{index}/{len(tasks)}] {task.county}: skipped")
            else:
                split_tiff_to_png(
                    input_tiff=input_tiff,
                    output_folder=output_folder,
                    province_name=province_name,
                    area_name=task.county,
                    tile_size=tile_size,
                    clean=True,
                )
                print(f"[{now_text()}] [{index}/{len(tasks)}] {task.county}: done")
        except Exception as exc:
            status = "failed"
            message = repr(exc)
            print(f"[{now_text()}] [{index}/{len(tasks)}] {task.county}: failed - {message}")

        png_count = count_pngs(output_folder)
        row: dict[str, object] = {
            "time": now_text(),
            "id": task.county_id,
            "city": task.city,
            "county": task.county,
            "ascii": task.ascii_name,
            "status": status,
            "png_count": png_count,
            "input_tiff": str(input_tiff),
            "output_folder": str(output_folder),
            "message": message,
            "elapsed_sec": round(time.time() - start, 2),
        }
        append_status(status_csv, row)
        results.append(row)

    summary: dict[str, object] = {
        "time": now_text(),
        "output_root": str(output_root),
        "county_count": len(results),
        "done": sum(1 for item in results if item["status"] == "done"),
        "skipped": sum(1 for item in results if item["status"] == "skipped"),
        "failed": sum(1 for item in results if item["status"] == "failed"),
        "png_count": sum(int(item["png_count"]) for item in results),
        "elapsed_sec": round(time.time() - batch_start, 2),
        "free_space_gb": round(shutil.disk_usage(output_root.anchor).free / (1024**3), 2),
        "results": results,
    }
    summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[{now_text()}] Batch finished: done={summary['done']}, "
        f"skipped={summary['skipped']}, failed={summary['failed']}, png={summary['png_count']}"
    )
    print(f"[{now_text()}] Summary: {summary_json}")
    return summary
