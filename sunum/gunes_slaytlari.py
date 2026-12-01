"""Dünyada güneş paneli sektörü: 3 slaytlık güncel sunum (IEA WEO 2026, IRENA 2026, TEİAŞ).

1) Kurulu güç gelişimi: dünya toplamı, güneş ve diğer yenilenebilir (GW); 2010, 2024, 2025 gerçekleşen,
   2035, 2040, 2050 Belirlenmiş Politikalar Senaryosu (STEPS).
2) Güneşin toplam ve yenilenebilir kurulu güç içindeki payı.
3) Ülkeler bazında güneş kurulu gücü (IRENA, 2025 sonu); Türkiye TEİAŞ.

Veri: data/weo_dunya.csv, data/irena_gunes_ulke.csv, TEİAŞ kurulu güç (data.teias_kurulu_guc).
Kullanım:
    PYTHONPATH=. python sunum/gunes_slaytlari.py [--cikti sunum/cikti/Dunya_Gunes_2026-11.pptx]
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from config import DATA_DIR
from src.energyatlas import data
from sunum.depolama_slaytlari import GRI, LACI, MUREKKEP, kutu, metin_degistir, rgb, tablo, temizle, yuvarlak_kutu
from sunum.uret import VARSAYILAN_SABLON, ek_yonelme, tr

KOK = Path(__file__).resolve().parent
GUNES = "#F2B705"
DIGER_YE = "#9DC3E6"
TOPLAM_KALAN = "#3A3F47"
ACIK_ZEMIN = "#F2F2F2"
SENARYO = "Stated Policies Scenario"
TARIHI = [2010, 2024, 2025]
PROJ = [2035, 2040, 2050]
KAYNAK_WEO = "Kaynak: IEA - World Energy Outlook 2026 (Belirlenmiş Politikalar Senaryosu, STEPS); Türkiye: TEİAŞ."


def ybbo(bas: float, son: float, yil: int) -> float:
    return (son / bas) ** (1 / yil) - 1


def yuzde(x: float, d: int = 1) -> str:
    return "%" + tr(x * 100, d)


def veri() -> dict:
    w = pd.read_csv(Path(DATA_DIR) / "weo_dunya.csv", encoding="utf-8-sig")
    k = w[w["gosterge"] == "Kurulu güç (GW)"]
    k = k[((k["senaryo"] == "Historical") & k["yil"].isin(TARIHI)) | ((k["senaryo"] == SENARYO) & k["yil"].isin(PROJ))]
    p = k.pivot_table(index="yil", columns="kaynak", values="deger")
    tablo_ = pd.DataFrame({"gunes": p["Solar PV"], "yenilenebilir": p["Renewables"], "toplam": p["Total"]})
    tablo_["diger_ye"] = tablo_["yenilenebilir"] - tablo_["gunes"]
    tablo_["kalan"] = tablo_["toplam"] - tablo_["yenilenebilir"]
    tablo_["gunes_toplam"] = tablo_["gunes"] / tablo_["toplam"]
    tablo_["gunes_ye"] = tablo_["gunes"] / tablo_["yenilenebilir"]
    t = data.teias_kurulu_guc().set_index("yil")
    tr25 = t.loc[2025]
    ulke = pd.read_csv(Path(DATA_DIR) / "irena_gunes_ulke.csv", encoding="utf-8-sig")
    return {"w": tablo_, "tr": tr25, "ulke": ulke}


def baslik(slide, alt: str) -> None:
    sh = next(s for s in slide.shapes if s.name == "Title 2")
    p = sh.text_frame.paragraphs[0]
    runs = p.runs
    for r in runs[1:-1]:
        r._r.getparent().remove(r._r)
    runs = p.runs
    runs[0].text = "Dünyada Güneş Paneli Sektörü –"
    runs[-1].text = f" {alt}"


def mesaj_ekle(slide, kalip, metin: str):
    el = copy.deepcopy(kalip)
    slide.shapes._spTree.append(el)
    sh = slide.shapes[-1]
    metin_degistir(sh, metin)
    return sh


def alt_baslik(slide, x, y, w, metin):
    kutu(slide, x, y, w, 0.3, metin, boyut=11, kalin=True)
    from sunum.depolama_slaytlari import cizgi
    cizgi(slide, x, y + 0.32, x + w, y + 0.32, renk=MUREKKEP, kalinlik=0.75)


def bilgi_kutusu(slide, x, y, w, h, satirlar):
    yuvarlak_kutu(slide, x, y, w, h, "", dolgu=ACIK_ZEMIN, cizgi=None)
    kutu(slide, x + 0.15, y + 0.06, w - 0.3, h - 0.12, satirlar, boyut=10, dikey=MSO_ANCHOR.MIDDLE, hizala=PP_ALIGN.CENTER)


# ------------------------------------------------------------------ slayt 1

def slayt_1(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Kurulu Güç Gelişimi")
    w = v["w"]
    g10, g25, g50 = w.loc[2010, "gunes"], w.loc[2025, "gunes"], w.loc[2050, "gunes"]
    mesaj_ekle(slide, kalip,
               f"Küresel güneş enerjisi kapasitesi 2010 yılında {tr(g10)} GW seviyesinden 2025 itibarıyla yaklaşık "
               f"{tr(g25)} GW’a ulaşmıştır. IEA’nın Belirlenmiş Politikalar Senaryosu’na göre 2050’de {tr(g50)} GW ile "
               f"dünya kurulu gücünün yaklaşık yarısını oluşturması beklenmektedir.")
    alt_baslik(slide, 0.55, 1.75, 4.4, "Kaynaklara Göre Dünya Toplam Kurulu Gücü (GW)")

    yillar = TARIHI + PROJ
    cd = CategoryChartData(number_format="#,##0")
    cd.categories = [str(y) if y <= 2025 else f"{y}*" for y in yillar]
    cd.add_series("Güneş", [float(w.loc[y, "gunes"]) for y in yillar])
    cd.add_series("Diğer Yenilenebilirler", [float(w.loc[y, "diger_ye"]) for y in yillar])
    cd.add_series("Diğer Kaynaklar", [float(w.loc[y, "kalan"]) for y in yillar])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(0.45), Inches(2.12), Inches(6.5), Inches(3.43), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(8.5)
    ch.font.size = Pt(9)
    pl = ch.plots[0]
    pl.gap_width = 70
    pl.overlap = 100
    for s, renk, yazi in zip(pl.series, (GUNES, DIGER_YE, TOPLAM_KALAN), (MUREKKEP, MUREKKEP, "#FFFFFF")):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(renk)
    # güneş etiketi (içeride), toplam etiketi (en üst segmentin üst ucunda, özel metin)
    gs = pl.series[0]
    gs.data_labels.show_value = True
    gs.data_labels.number_format = "#,##0"
    gs.data_labels.number_format_is_linked = False
    gs.data_labels.font.size = Pt(8.5)
    gs.data_labels.font.bold = True
    gs.data_labels.position = XL_LABEL_POSITION.INSIDE_BASE
    ust = pl.series[2]
    for i, y in enumerate(yillar):
        dl = ust.points[i].data_label
        tf = dl.text_frame
        tf.text = tr(float(w.loc[y, "toplam"]))
        r = tf.paragraphs[0].runs[0]
        r.font.size = Pt(9)
        r.font.bold = True
        r.font.color.rgb = rgb("#FFFFFF")
        dl.position = XL_LABEL_POSITION.INSIDE_END
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.category_axis.tick_labels.font.size = Pt(9)
    ch.category_axis.format.line.color.rgb = rgb("#BFC5CE")
    kutu(slide, 0.55, 5.55, 6.3, 0.22, "* Projeksiyon: IEA Belirlenmiş Politikalar Senaryosu (STEPS). Etiketler: güneş (alt) ve "
         "toplam kurulu güç (üst).", boyut=7.5, italik=True, renk=GRI)

    # sağ: YBBO tablosu
    x0 = 7.2
    alt_baslik(slide, x0, 1.75, 3.2, "Yıllık Bileşik Büyüme (YBBO)")
    donemler = [(2010, 2025), (2025, 2035), (2035, 2040), (2040, 2050), (2025, 2050)]
    satirlar = []
    for ad, kol in (("Güneş", "gunes"), ("Diğer yen.", "diger_ye"), ("Toplam", "toplam")):
        satirlar.append([ad] + [yuzde(ybbo(w.loc[a, kol], w.loc[b, kol], b - a)) for a, b in donemler])
    satirlar_t = [[f"{a}–{str(b)[2:]}"] + [satir[i + 1] for satir in satirlar] for i, (a, b) in enumerate(donemler)]
    tablo(slide, x0, 2.2, [0.8, 0.8, 0.8, 0.8], 0.34, ["Dönem", "Güneş", "Diğer yen.", "Toplam"], satirlar_t,
          boyut=9, sutun_dolgu={1: "#FFF4CC"})
    kutu(slide, x0, 4.32, 3.2, 0.5, "Güneş, 2010–2025 döneminde diğer tüm kaynaklardan hızlı büyümüş; 2025 sonrasında da "
         "toplam kapasite artışının ana kaynağı olmaya devam etmektedir.", boyut=8.5, renk=GRI, italik=True)

    trv = v["tr"]
    pay = trv["gunes_gw"] / g25
    bilgi_kutusu(slide, 1.6, 5.88, 7.6, 0.68,
                 [[(f"2025 yılı itibarıyla Türkiye’nin güneş enerjisi kurulu gücü yaklaşık {tr(trv['gunes_gw'], 1)} GW "
                    f"seviyesine ulaşmış olup, ", {}),
                   (f"küresel güneş enerjisi kurulu gücü içindeki payı yaklaşık %{tr(pay * 100)} ", {"kalin": True}),
                   ("düzeyindedir.", {})]])
    kutu(slide, 0.55, 6.86, 9.5, 0.28, KAYNAK_WEO, boyut=8, italik=True)


# ------------------------------------------------------------------ slayt 2

def slayt_2(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Kurulu Güç İçinde Güneşin Payı")
    w = v["w"]
    yillar = TARIHI + PROJ
    p35, p50 = w.loc[2035, "gunes_ye"], w.loc[2050, "gunes_ye"]
    mesaj_ekle(slide, kalip,
               f"Güneşin yenilenebilir kapasite içindeki payı 2025’te %{tr(w.loc[2025, 'gunes_ye'] * 100)} iken orta-uzun "
               f"vadede %{tr(p35 * 100)}–%{tr(p50 * 100)} bandına yükselerek güneş enerjisinin, enerji dönüşümünün ana "
               f"sürükleyici kaynaklarından biri olarak öne çıkması beklenmektedir.")
    alt_baslik(slide, 0.55, 1.75, 4.4, "Dünya Toplam Kurulu Gücü İçinde Güneş Payı")

    cd = CategoryChartData(number_format='"%"0')
    cd.categories = [str(y) if y <= 2025 else f"{y}*" for y in yillar]
    cd.add_series("Güneş / Toplam", [float(w.loc[y, "gunes_toplam"]) * 100 for y in yillar])
    cd.add_series("Güneş / Yenilenebilir", [float(w.loc[y, "gunes_ye"]) * 100 for y in yillar])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.45), Inches(2.12), Inches(9.9), Inches(2.88), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(8.5)
    ch.font.size = Pt(9)
    for s, renk, konum in zip(ch.plots[0].series, (MUREKKEP, "#5B9BD5"), (XL_LABEL_POSITION.BELOW, XL_LABEL_POSITION.ABOVE)):
        s.smooth = False
        s.format.line.color.rgb = rgb(renk)
        s.format.line.width = Pt(1.5)
        s.marker.style = XL_MARKER_STYLE.CIRCLE
        s.marker.size = 8
        s.marker.format.fill.solid()
        s.marker.format.fill.fore_color.rgb = rgb(renk)
        s.marker.format.line.color.rgb = rgb(renk)
        s.data_labels.show_value = True
        s.data_labels.number_format = '"%"0'
        s.data_labels.number_format_is_linked = False
        s.data_labels.font.size = Pt(9)
        s.data_labels.font.bold = True
        s.data_labels.font.color.rgb = rgb(renk)
        s.data_labels.position = konum
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.value_axis.maximum_scale = 85
    ch.value_axis.minimum_scale = -8
    ch.category_axis.tick_labels.font.size = Pt(9)
    ch.category_axis.format.line.color.rgb = rgb("#BFC5CE")
    kutu(slide, 0.55, 5.0, 9.5, 0.22, "* Projeksiyon: IEA Belirlenmiş Politikalar Senaryosu (STEPS).", boyut=7.5,
         italik=True, renk=GRI)

    trv = v["tr"]
    bilgi_kutusu(slide, 1.6, 5.3, 7.6, 1.3, [
        [(f"2025 yılı itibarıyla Türkiye’nin toplam kurulu gücü {tr(trv['toplam_gw'], 1)} GW seviyesine ulaşmış olup, ", {}),
         (f"güneş enerjisinin toplam kurulu güç içindeki payı yaklaşık %{tr(trv['gunes_pct'])} ", {"kalin": True}),
         ("düzeyinde gerçekleşmiştir.", {})],
        [("", {"boyut": 5})],
        [(f"2025 yılında toplam yenilenebilir kurulu güç ise {tr(trv['yenilenebilir_gw'], 1)} GW seviyesinde olup, ", {}),
         (f"güneş enerjisinin toplam yenilenebilir kurulu güç içindeki payı yaklaşık "
          f"%{tr(trv['gunes_gw'] / trv['yenilenebilir_gw'] * 100)} ", {"kalin": True, "renk": "#2E75B6"}),
         ("düzeyinde gerçekleşmiştir.", {})]])
    kutu(slide, 0.55, 6.86, 9.5, 0.28, KAYNAK_WEO, boyut=8, italik=True)


# ------------------------------------------------------------------ slayt 3

def slayt_3(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Ülkeler Bazında Kurulu Güç Gelişimi")
    u = v["ulke"].copy()
    trv = v["tr"]
    # Türkiye: TEİAŞ yıl sonu değeri (IRENA yerine)
    u.loc[u["iso3"] == "TUR", "gunes_mw_2025"] = float(trv["gunes_gw"]) * 1000
    u = u.sort_values("gunes_mw_2025", ascending=False).reset_index(drop=True)
    u["sira"] = range(1, len(u) + 1)
    sira_tr = int(u.loc[u["iso3"] == "TUR", "sira"].iloc[0])
    goster = u.head(12)
    cin = u.iloc[0]
    mesaj_ekle(slide, kalip,
               f"Küresel güneş enerjisi kurulu gücünde Çin {tr(cin['gunes_mw_2025'] / 1000)} GW ile açık ara lider konumda "
               f"bulunurken; ABD, Hindistan ve Almanya Çin’i takip etmektedir. Türkiye ise 2025 yıl sonu itibarıyla "
               f"yaklaşık {tr(trv['gunes_gw'], 1)} GW kurulu güçle dünyada {sira_tr}. sıradadır.")
    alt_baslik(slide, 0.55, 1.75, 4.6, "Ülkeler Bazında Güneş Kurulu Gücü (2025 sonu, GW)")

    # sol: başlık rakamı
    dunya_irena = 2388.4  # IRENA, 2025 sonu, güneş PV (Renewable Capacity Statistics 2026)
    yuvarlak_kutu(slide, 0.55, 2.25, 2.7, 2.85, "", dolgu=ACIK_ZEMIN, cizgi=None)
    kutu(slide, 0.65, 2.38, 2.5, 2.6,
         [[(tr(dunya_irena), {"boyut": 34, "kalin": True, "renk": LACI}), (" GW", {"boyut": 14, "kalin": True, "renk": LACI})],
          [("DÜNYA GÜNEŞ ENERJİSİ", {"boyut": 10, "kalin": True, "renk": LACI})],
          [("KURULU GÜCÜ (2025, IRENA)", {"boyut": 10, "kalin": True, "renk": LACI})],
          [("", {"boyut": 6})],
          [(f"2025’te +{tr(dunya_irena - 1875.7)} GW", {"boyut": 11, "kalin": True, "renk": "#B8860B"})],
          [(f"(%{tr((dunya_irena / 1875.7 - 1) * 100, 1)} artış)", {"boyut": 9, "renk": GRI})],
          [("", {"boyut": 6})],
          [(f"Çin’in payı %{tr(cin['gunes_mw_2025'] / 1000 / dunya_irena * 100)}", {"boyut": 10, "renk": MUREKKEP})]],
         hizala=PP_ALIGN.CENTER, dikey=MSO_ANCHOR.MIDDLE)

    # sağ: yatay çubuk (2024 ve 2025)
    kat = [f"{int(r.sira)}. {r.ulke if r.ulke != 'Amerika Birleşik Devletleri' else 'ABD'}" for r in goster.itertuples()]
    cd = CategoryChartData(number_format="#,##0")
    cd.categories = kat
    cd.add_series("2024", [float(x) / 1000 for x in goster["gunes_mw_2024"]])
    cd.add_series("2025", [float(x) / 1000 for x in goster["gunes_mw_2025"]])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(3.45), Inches(2.1), Inches(6.95), Inches(4.2), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(8.5)
    ch.font.size = Pt(9)
    pl = ch.plots[0]
    pl.gap_width = 35
    pl.overlap = 0
    s24, s25 = pl.series
    s24.format.fill.solid()
    s24.format.fill.fore_color.rgb = rgb("#C9D3DF")
    s25.format.fill.solid()
    s25.format.fill.fore_color.rgb = rgb(LACI)
    s25.data_labels.show_value = True
    s25.data_labels.number_format = "#,##0"
    s25.data_labels.number_format_is_linked = False
    s25.data_labels.font.size = Pt(8.5)
    s25.data_labels.font.bold = True
    s25.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    for i, r in enumerate(goster.itertuples()):
        if r.iso3 == "TUR":
            pt = s25.points[i]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = rgb("#C0392B")
    ch.category_axis.reverse_order = True
    ch.category_axis.tick_labels.font.size = Pt(9)
    ch.category_axis.format.line.color.rgb = rgb("#BFC5CE")
    va = ch.value_axis
    va.visible = False
    va.has_major_gridlines = False
    va.maximum_scale = 1350
    va.minimum_scale = 0
    kutu(slide, 0.55, 5.2, 2.7, 0.9,
         [f"Türkiye: 2024’te {tr(float(u.loc[u.iso3 == 'TUR', 'gunes_mw_2024'].iloc[0]) / 1000, 1)} GW, "
          f"2025 sonunda {tr(trv['gunes_gw'], 1)} GW (TEİAŞ). Hollanda ve Polonya ile benzer ölçektedir."],
         boyut=8.5, renk=MUREKKEP, italik=True)
    kutu(slide, 0.55, 6.62, 9.8, 0.24,
         "* IRENA verisi büyük ölçüde AC bazlıdır; IEA’nın DC bazlı dünya toplamı (2025: 2.823 GW) bu nedenle daha yüksektir. "
         "Türkiye için TEİAŞ 2025 yıl sonu değeri kullanılmıştır.", boyut=7.5, italik=True, renk=GRI)
    kutu(slide, 0.55, 6.86, 9.8, 0.28, "Kaynak: IRENA - Renewable Energy Statistics 2026 (H2); Türkiye: TEİAŞ.",
         boyut=8, italik=True)


def uret(cikti: Path, sablon: Path = VARSAYILAN_SABLON) -> Path:
    v = veri()
    prs = Presentation(str(sablon))
    sl = list(prs.slides)
    kalip = copy.deepcopy(next(s for s in sl[11].shapes if s.name == "TextBox 3")._element)
    secili = (3, 4, 5)
    lst = prs.slides._sldIdLst
    for i, sld in reversed(list(enumerate(list(lst), start=1))):
        if i not in secili:
            prs.part.drop_rel(sld.rId)
            lst.remove(sld)
    s1, s2, s3 = prs.slides
    slayt_1(s1, v, kalip)
    slayt_2(s2, v, kalip)
    slayt_3(s3, v, kalip)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(cikti))
    return cikti


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", type=Path, default=KOK / "cikti" / "Dunya_Gunes_2026-11.pptx")
    a = ap.parse_args()
    print("Yazıldı:", uret(a.cikti))


if __name__ == "__main__":
    main()
