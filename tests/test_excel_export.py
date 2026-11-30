import io

import openpyxl

from src.energyatlas import excel_export


def test_kitap_sayfalari():
    wb = openpyxl.load_workbook(io.BytesIO(excel_export.olustur()))
    assert wb.sheetnames[0] == "İçindekiler"
    assert "YEK çıkış takvimi" in wb.sheetnames
    assert "teias_kurulu_guc" in wb.sheetnames
    assert all(len(ad) <= 31 for ad in wb.sheetnames)
    assert len(set(wb.sheetnames)) == len(wb.sheetnames)
