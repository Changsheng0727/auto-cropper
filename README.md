# Gansu Auto Cropper

把甘肃县区整幅 GeoTIFF 影像批量裁剪成 `512x512` PNG 切片，并按“市州 / 县区”目录分组输出。

## 功能

- 批量读取整县 GeoTIFF：例如 `gansu_001_5m_clipped.tif`
- 按固定尺寸切成 PNG 小图，默认 `512x512`
- 自动跳过全黑切片
- 从县界 DBF 属性中读取市州归属，并按市州分目录
- 为每个县区生成 `tiles_manifest.json`
- 生成批处理状态表 `batch_crop_status.csv` 和汇总文件 `batch_crop_summary.json`
- 支持断点跳过：已有 manifest 和 PNG 时默认不重复裁剪

## 目录结构

```text
gansu-auto-cropper/
  src/gansu_cropper/
    batch.py          # 批量调度
    cli.py            # 命令行入口
    dbf.py            # 轻量 DBF 读取
    tile_splitter.py  # 单幅 TIFF 切片
  configs/
    gansu.example.json
  scripts/
    run_gansu_example.ps1
```

## 安装依赖

```powershell
cd path\to\gansu-auto-cropper
python -m pip install -r requirements.txt
```

## 运行

本项目不内置任何固定磁盘路径。运行前必须先把示例配置复制成自己的本地配置，并修改里面所有 `CHANGE_ME` 路径：

```powershell
copy configs\gansu.example.json configs\gansu.local.json
notepad configs\gansu.local.json
```

然后运行：

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json
```

也可以不使用配置文件，直接传入路径：

```powershell
python -m gansu_cropper.cli `
  --input-dir path\to\gansu_5m_whole_downloads `
  --estimate-csv path\to\gansu_5m_county_estimate.csv `
  --dbf-dir path\to\split_counties_fixed `
  --output-root path\to\output\gansu_512x512_by_city
```

只跑指定县区：

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json --only 1,8,71
```

强制重跑：

```powershell
python -m gansu_cropper.cli --config configs\gansu.local.json --redo
```

## 输出

默认输出结构：

```text
path\to\output\gansu_512x512_by_city/
  酒泉市/
    001_阿克塞哈萨克族自治县/
      GanSu-阿克塞哈萨克族自治县-0-0.png
      tiles_manifest.json
  _logs/
  batch_crop_status.csv
  batch_crop_summary.json
```

## 注意

GeoTIFF 和 PNG 结果体积很大，不应提交到 Git。仓库中的 `.gitignore` 已排除常见数据、日志和输出目录。
