# Auto Cropper

This project batch-crops GeoTIFF imagery into fixed-size PNG tiles and groups the outputs by administrative region.

The current examples use Gansu Province because that was the first production dataset, but the workflow is not limited to Gansu. You can use it for any province, city, county set, or custom region as long as you provide:

- A folder of source GeoTIFF images
- A CSV that maps each region ID to the corresponding TIFF name
- DBF boundary attributes that contain the upper-level administrative grouping
- An output folder

## Features

- Batch split GeoTIFF files into PNG tiles, default `512x512`
- Skip fully black tiles automatically
- Group output folders by city, prefecture, or another upper-level administrative unit
- Generate one `tiles_manifest.json` per region
- Generate batch status and summary files
- Skip already completed regions by default, so reruns are safe
- Use Gansu Province as an example dataset, while keeping the pipeline reusable for other regions

## Project Structure

```text
auto-cropper/
  src/gansu_cropper/
    batch.py          # Batch orchestration
    cli.py            # Command-line entry point
    dbf.py            # Lightweight DBF reader
    tile_splitter.py  # Single GeoTIFF tiling logic
  configs/
    gansu.example.json
  scripts/
    run_gansu_example.ps1
```

Note: module and example config names still contain `gansu` because this project was first built from a Gansu dataset. The logic itself is generic.

## Install

```powershell
cd path\to\auto-cropper
python -m pip install -r requirements.txt
```

## Configure Paths

This project does not include fixed local disk paths. Before running, copy the example config and edit every `CHANGE_ME` value.

```powershell
copy configs\gansu.example.json configs\gansu.local.json
notepad configs\gansu.local.json
```

Example config fields:

```json
{
  "input_dir": "CHANGE_ME/path/to/source_geotiffs",
  "estimate_csv": "CHANGE_ME/path/to/region_estimate.csv",
  "dbf_dir": "CHANGE_ME/path/to/split_boundaries",
  "output_root": "CHANGE_ME/path/to/output_tiles",
  "province_name": "YourProvinceOrRegionName",
  "tile_size": 512
}
```

For another province or region, create your own local config with the same fields and point them to your data.

## Run

Run with a config file:

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json
```

Or pass paths directly:

```powershell
python -m gansu_cropper.cli `
  --input-dir path\to\source_geotiffs `
  --estimate-csv path\to\region_estimate.csv `
  --dbf-dir path\to\split_boundaries `
  --output-root path\to\output_tiles
```

Run selected region IDs only:

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json --only 1,8,71
```

Force rerun:

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json --redo
```

## Output

Example output structure:

```text
path\to\output_tiles/
  UpperLevelRegion/
    001_RegionName/
      YourProvinceOrRegionName-RegionName-0-0.png
      tiles_manifest.json
  _logs/
  batch_crop_status.csv
  batch_crop_summary.json
```

For non-Gansu datasets, the folder names come from your DBF attributes and CSV records.

## Notes

GeoTIFF and PNG outputs can be very large. Do not commit generated imagery, logs, or local data to Git. The repository `.gitignore` excludes common raster, GIS, log, and output files.

## Feedback and Contact

If you run into a problem, please open a GitHub issue. You can also contact me by email:

`2821452633@qq.com`

如果使用过程中遇到问题，欢迎在 GitHub Issues 中提出，也可以通过上面的邮箱联系我。
