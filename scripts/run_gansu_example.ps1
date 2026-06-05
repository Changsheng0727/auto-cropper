$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

E:\Python312\python.exe -m gansu_cropper.cli `
  --input-dir E:\yanjiusheng\gansu_5m_whole_downloads `
  --estimate-csv E:\yanjiusheng\gansu_arcgis_ready\gansu_5m_county_estimate.csv `
  --dbf-dir E:\yanjiusheng\gansu_arcgis_ready\split_counties_fixed `
  --output-root D:\clinic\gansu_512x512_by_city
