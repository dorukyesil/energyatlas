from src.energyatlas import data, yek_analiz as ya


def test_ozet_ve_kaynaklar():
    df = data.yek_listesi()
    o = ya.ozet(df)
    assert o["tesis"] == 667 and abs(o["mwe"] - 14503.9) < 1
    assert ya.kaynak_ozeti(df)["tesis"].sum() == 667


def test_cikis_takvimi_tutarli():
    df = data.yek_listesi()
    c = ya.cikis_ozeti(df)
    assert c["tesis"].sum() == 667
    assert abs(c["kumulatif_pay"].iloc[-1] - 1) < 1e-9
    c27 = c[c["cikis_yili"] == 2027].iloc[0]
    assert c27["tesis"] == 96
    assert abs(ya.cikis_pivot(df, "mwe").loc["2027", "Toplam"] - c27["mwe"]) < 1e-6
    assert len(ya.firma_cikis(df, 2027)) > 0


def test_6b_ayri():
    df = data.yek_listesi()
    assert len(ya.yalniz_yerli_katki(df)) == 4
    assert len(ya.ana(df)) == 667
