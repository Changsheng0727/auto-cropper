from pathlib import Path

from gansu_cropper.batch import safe_name
from gansu_cropper.dbf import load_city_map


def test_safe_name_replaces_windows_reserved_chars():
    assert safe_name('a<b>c:d/e\\f|g?h*i') == "a_b_c_d_e_f_g_h_i"


def test_load_city_map_reads_sample_data():
    dbf_dir = Path(r"E:\yanjiusheng\gansu_arcgis_ready\split_counties_fixed")
    if not dbf_dir.exists():
        return
    city_map = load_city_map(dbf_dir)
    assert city_map[1]["city"] == "酒泉市"
    assert city_map[8]["city"] == "临夏回族自治州"
