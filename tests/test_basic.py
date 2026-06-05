from gansu_cropper.batch import safe_name


def test_safe_name_replaces_windows_reserved_chars():
    assert safe_name('a<b>c:d/e\\f|g?h*i') == "a_b_c_d_e_f_g_h_i"
