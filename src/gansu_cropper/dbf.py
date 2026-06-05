from __future__ import annotations

import struct
from pathlib import Path


def _decode(raw: bytes, encodings: tuple[str, ...] = ("utf-8", "gbk")) -> str:
    for encoding in encodings:
        try:
            return raw.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    return raw.decode(encodings[0], "replace").strip()


def read_first_record(dbf_path: Path) -> dict[str, str]:
    """Read the first record from a small DBF file.

    This lightweight parser is enough for the county boundary DBF files used by
    this project, and avoids requiring geopandas/fiona just to read attributes.
    """
    raw = dbf_path.read_bytes()
    if len(raw) < 33:
        raise ValueError(f"DBF file is too small: {dbf_path}")

    header_len = struct.unpack("<H", raw[8:10])[0]
    record_len = struct.unpack("<H", raw[10:12])[0]

    fields: list[tuple[str, int]] = []
    pos = 32
    while pos < len(raw) and raw[pos] != 0x0D:
        desc = raw[pos : pos + 32]
        name = _decode(desc[:11].split(b"\x00", 1)[0])
        length = desc[16]
        fields.append((name, length))
        pos += 32

    record = raw[header_len : header_len + record_len]
    if not record:
        return {}

    values: dict[str, str] = {}
    offset = 1
    for name, length in fields:
        values[name] = _decode(record[offset : offset + length])
        offset += length
    return values


def load_city_map(dbf_dir: Path) -> dict[int, dict[str, str]]:
    """Load county id -> city/county mapping from split county DBF files."""
    city_map: dict[int, dict[str, str]] = {}
    for dbf_path in dbf_dir.glob("*.dbf"):
        first = dbf_path.stem.split("_", 1)[0]
        if not first.isdigit():
            continue

        values = read_first_record(dbf_path)
        city_map[int(first)] = {
            "city": values.get("市") or "未分组",
            "county": values.get("NAME") or dbf_path.stem.split("_", 1)[-1],
        }
    return city_map
