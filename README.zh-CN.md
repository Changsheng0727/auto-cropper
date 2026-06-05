# Auto Cropper

[English](README.md) | [中文](README.zh-CN.md)

本项目用于将 GeoTIFF 影像批量裁剪为固定尺寸 PNG 切片，并按行政区或自定义区域分组输出。

当前示例使用甘肃省数据，因为这是项目最早落地使用的数据集；但工作流并不局限于甘肃。只要你准备好下面这些数据，就可以用于任意省份、城市、县区集合或自定义区域：

- 源 GeoTIFF 影像文件夹
- 区域估算 CSV，用于把区域 ID 映射到对应的 TIFF 名称
- DBF 边界属性文件，用于读取上级行政区或分组信息
- 输出文件夹

## 功能

- 批量将 GeoTIFF 切分为 PNG 小图，默认尺寸为 `512x512`
- 自动跳过全黑切片
- 按城市、州、市辖区或其他上级区域分组输出
- 为每个区域生成一个 `tiles_manifest.json`
- 生成批处理状态表和汇总文件
- 默认跳过已经完成的区域，方便断点续跑
- 甘肃省只是示例数据，核心流程可以复用于其他省份或区域

## 项目结构

```text
auto-cropper/
  src/gansu_cropper/
    batch.py          # 批量调度
    cli.py            # 命令行入口
    dbf.py            # 轻量 DBF 读取器
    tile_splitter.py  # 单幅 GeoTIFF 切片逻辑
  configs/
    gansu.example.json
  scripts/
    run_gansu_example.ps1
```

说明：模块名和示例配置名中仍保留 `gansu`，是因为项目最初从甘肃数据集整理而来；程序逻辑本身是通用的。

## 安装

```powershell
cd path\to\auto-cropper
python -m pip install -r requirements.txt
```

## 配置路径

本项目不内置固定本机路径。运行前请复制示例配置，并修改其中所有 `CHANGE_ME` 路径。

```powershell
copy configs\gansu.example.json configs\gansu.local.json
notepad configs\gansu.local.json
```

示例配置字段：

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

如果要处理其他省份或区域，创建自己的本地配置文件，保留相同字段，并把路径指向你的数据即可。

## 运行

使用配置文件运行：

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json
```

也可以直接传入路径：

```powershell
python -m gansu_cropper.cli `
  --input-dir path\to\source_geotiffs `
  --estimate-csv path\to\region_estimate.csv `
  --dbf-dir path\to\split_boundaries `
  --output-root path\to\output_tiles
```

只运行指定区域 ID：

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json --only 1,8,71
```

强制重跑：

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json --redo
```

## 输出

示例输出结构：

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

对于非甘肃数据集，文件夹名称来自你的 DBF 属性和 CSV 记录。

## 注意事项

GeoTIFF 和 PNG 结果文件通常很大。不要把生成的影像、日志或本地数据提交到 Git。仓库中的 `.gitignore` 已排除常见栅格、GIS、日志和输出文件。

## 反馈与联系

如果使用过程中遇到问题，欢迎在 GitHub Issues 中提出，也可以通过下面的邮箱联系我：

`2821452633@qq.com`
