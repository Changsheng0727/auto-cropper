from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image


@dataclass(frozen=True)
class SplitResult:
    input_tiff: Path
    output_folder: Path
    saved_count: int
    removed_black_count: int
    n_rows: int
    n_cols: int
    manifest_path: Path


def is_all_black(tile_array: np.ndarray) -> bool:
    return bool(np.all(tile_array == 0))


def clean_previous_tiles(output_folder: Path) -> None:
    output_folder.mkdir(parents=True, exist_ok=True)
    for path in output_folder.iterdir():
        if path.is_file() and (path.suffix.lower() == ".png" or path.name == "tiles_manifest.json"):
            path.unlink()


def _to_image(tile_array: np.ndarray) -> Image.Image:
    if tile_array.ndim == 2:
        return Image.fromarray(tile_array)

    if tile_array.ndim != 3:
        raise ValueError(f"Unsupported tile dimensions: {tile_array.shape}")

    tile_array = np.transpose(tile_array, (1, 2, 0))
    channels = tile_array.shape[2]
    if channels == 1:
        return Image.fromarray(tile_array[:, :, 0])
    if channels == 3:
        return Image.fromarray(tile_array, mode="RGB")
    if channels == 4:
        return Image.fromarray(tile_array, mode="RGBA")
    raise ValueError(f"Unsupported band count: {channels}; only 1/3/4 bands are supported")


def save_png(tile_array: np.ndarray, save_path: Path) -> None:
    image = _to_image(tile_array)
    image.save(save_path)


def split_tiff_to_png(
    input_tiff: Path,
    output_folder: Path,
    province_name: str = "Region",
    area_name: str = "unknown",
    tile_size: int = 512,
    clean: bool = False,
    skip_black: bool = True,
) -> SplitResult:
    """Split a GeoTIFF into fixed-size PNG tiles."""
    input_tiff = Path(input_tiff)
    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)
    if clean:
        clean_previous_tiles(output_folder)

    saved_tiles: list[dict[str, int | str]] = []
    removed_black_count = 0

    with rasterio.open(input_tiff) as src:
        width = src.width
        height = src.height
        band_count = src.count
        dtype = src.dtypes[0]
        crs = src.crs.to_string() if src.crs else None
        transform = list(src.transform)
        nodata = src.nodata

        n_rows = math.ceil(height / tile_size)
        n_cols = math.ceil(width / tile_size)

        for row in range(n_rows):
            for col in range(n_cols):
                row_start = row * tile_size
                col_start = col * tile_size
                row_stop = min(row_start + tile_size, height)
                col_stop = min(col_start + tile_size, width)

                window = rasterio.windows.Window(
                    col_off=col_start,
                    row_off=row_start,
                    width=col_stop - col_start,
                    height=row_stop - row_start,
                )
                data = src.read(window=window)

                if band_count == 1:
                    padded = np.zeros((tile_size, tile_size), dtype=data.dtype)
                    padded[: data.shape[1], : data.shape[2]] = data[0]
                else:
                    padded = np.zeros((band_count, tile_size, tile_size), dtype=data.dtype)
                    padded[:, : data.shape[1], : data.shape[2]] = data

                if skip_black and is_all_black(padded):
                    removed_black_count += 1
                    continue

                filename = f"{province_name}-{area_name}-{row}-{col}.png"
                save_png(padded, output_folder / filename)
                saved_tiles.append({"filename": filename, "row": row, "col": col})

    manifest_path = output_folder / "tiles_manifest.json"
    manifest = {
        "source_tiff": str(input_tiff.resolve()),
        "province_name": province_name,
        "area_name": area_name,
        "tile_size": tile_size,
        "original_width": width,
        "original_height": height,
        "bands": band_count,
        "dtype": dtype,
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
        "n_rows": n_rows,
        "n_cols": n_cols,
        "removed_black_count": removed_black_count,
        "saved_tiles": saved_tiles,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return SplitResult(
        input_tiff=input_tiff,
        output_folder=output_folder,
        saved_count=len(saved_tiles),
        removed_black_count=removed_black_count,
        n_rows=n_rows,
        n_cols=n_cols,
        manifest_path=manifest_path,
    )
