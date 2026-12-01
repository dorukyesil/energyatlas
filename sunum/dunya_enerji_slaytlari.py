"""Dünya enerji sektörü: 5 slaytlık güncel sunum; tüm kaynaklar, öne çıkan kaynak olarak güneş vurgulu.

1) Kaynaklara göre dünya kurulu gücü (GW): 2010, 2024, 2025 gerçekleşen; 2035, 2040, 2050 STEPS.
2) Elektrik üretiminde kaynak payları (%), aynı yıllar.
3) Ülke ve bölgelere göre elektrik üretimi kaynak dağılımı (2025); Türkiye TEİAŞ.
4) Küresel enerji yatırımları, kategori bazında (2015-2025).
5) Bölgelere göre enerji yatırımları (2025).

Veri: data/weo_dunya.csv, data/weo_2026.csv (IEA WEO 2026), data/yatirim_bolge.csv (IEA World Energy
Investment 2025), TEİAŞ (data.teias_kurulu_guc, data.teias_uretim).
Kullanım:
    PYTHONPATH=. python sunum/dunya_enerji_slaytlari.py [--cikti sunum/cikti/Dunya_Enerji_Sektoru_2026-11.pptx]
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from config import DATA_DIR
from src.energyatlas import data
from sunum.depolama_slaytlari import GRI, LACI, MUREKKEP, cizgi, kutu, metin_degistir, rgb, tablo, temizle, yuvarlak_kutu
from sunum.depolama_slaytlari import ek_iyelik, ek_iyelik_belirtme
from sunum.uret import VARSAYILAN_SABLON, _dort, _son_ses, ek_yonelme, tr

KOK = Path(__file__).resolve().parent
ON_EK = "Dünya Enerji Sektörü –"
SENARYO = "Stated Policies Scenario"
TARIHI = [2010, 2024, 2025]
PROJ = [2035, 2040, 2050]
YILLAR = TARIHI + PROJ
ACIK_ZEMIN = "#F2F2F2"
GUNES_VURGU = "#FFF4CC"

# kaynak renkleri (theme.kaynak_rengi ile uyumlu; fosil kaynaklar koyu tonlarda)
R = {"Güneş": "#E8B317", "Rüzgar": "#2E8B57", "Hidro": "#2F6FB0", "Diğer yenilenebilir": "#7FB3D5",
     "Nükleer": "#8E6C8A", "Diğer": "#A6A6A6", "Doğal gaz": "#595959", "Kömür": "#1F1F1F"}
YAZI = {"Güneş": MUREKKEP, "Rüzgar": "#FFFFFF", "Hidro": "#FFFFFF", "Diğer yenilenebilir": MUREKKEP,
        "Nükleer": "#FFFFFF", "Diğer": MUREKKEP, "Doğal gaz": "#FFFFFF", "Kömür": "#FFFFFF"}
KAYNAK_WEO = "Kaynak: IEA - World Energy Outlook 2026 (Belirlenmiş Politikalar Senaryosu, STEPS); Türkiye: TEİAŞ."
KAYNAK_WEI = "Kaynak: IEA - World Energy Investment 2025 (2024 sabit fiyatlarla, milyar USD; 2025 tahmini)."


def ybbo(bas: float, son: float, yil: int) -> float:
    return (son / bas) ** (1 / yil) - 1


def yz(x: float, d: int = 1) -> str:
    return ("-%" if x < 0 else "%") + tr(abs(x) * 100, d)


_SERT = {3, 4, 5, 40, 60, 70}  # okunuşu sert ünsüzle biten: üç, dört, beş, kırk, altmış, yetmiş


def _sert(n: float) -> bool:
    n = int(round(n))
    return (n % 10 in _SERT) if n % 10 else (n % 100 in _SERT)


def ek_dir(n: float) -> str:
    """'%60’tır', '%13’tür', '%20’dir' gibi ek fiil."""
    v, _ = _son_ses(round(n))
    return "’" + ("t" if _sert(n) else "d") + _dort(v) + "r"


def ek_den(n: float) -> str:
    """'%8’den', '%25’ten' gibi ayrılma eki."""
    v, sesli = _son_ses(round(n))
    return "’" + ("t" if _sert(n) else "d") + ("a" if v in "aıou" else "e") + "n"


def p_(x: float) -> float:
    return round(x * 100)


# ------------------------------------------------------------------ veri

def _kaynak_tablosu(df: pd.DataFrame) -> pd.DataFrame:
    """WEO kaynak satırlarından portal kaynak gruplarını üretir (Diğer = toplamdan kalan, petrol vb.)."""
    t = pd.DataFrame({
        "Güneş": df["Solar PV"], "Rüzgar": df["Wind"], "Hidro": df["Hydro"],
        "Diğer yenilenebilir": df["Renewables"] - df["Solar PV"] - df["Wind"] - df["Hydro"],
        "Nükleer": df["Nuclear"], "Doğal gaz": df["Natural gas: unabated"], "Kömür": df["Coal: unabated"]})
    t["Diğer"] = df["Total"] - t.sum(axis=1)
    t["Toplam"] = df["Total"]
    t["Yenilenebilir"] = df["Renewables"]
    return t


def veri() -> dict:
    w = pd.read_csv(Path(DATA_DIR) / "weo_dunya.csv", encoding="utf-8-sig")
    w = w[((w["senaryo"] == "Historical") & w["yil"].isin(TARIHI)) | ((w["senaryo"] == SENARYO) & w["yil"].isin(PROJ))]
    kap = _kaynak_tablosu(w[w["gosterge"] == "Kurulu güç (GW)"].pivot_table(index="yil", columns="kaynak", values="deger"))
    ure = _kaynak_tablosu(w[w["gosterge"] == "Elektrik üretimi (TWh)"].pivot_table(index="yil", columns="kaynak", values="deger"))

    x = pd.read_csv(Path(DATA_DIR) / "weo_2026.csv", encoding="utf-8-sig")
    g = x[(x["birim"] == "TWh") & (x["akis"] == "Electricity generation") & (x["senaryo"] == "Gerçekleşen") & (x["yil"] == 2025)]
    bolge = g.pivot_table(index="kapsam", columns="urun", values="deger")

    yat = pd.read_csv(Path(DATA_DIR) / "yatirim_bolge.csv", encoding="utf-8-sig")
    tk = data.teias_kurulu_guc().set_index("yil").loc[2025]
    tu = data.teias_uretim().set_index("yil").loc[2025]
    return {"kap": kap, "ure": ure, "bolge": bolge, "yat": yat, "tk": tk, "tu": tu}


# ------------------------------------------------------------------ ortak çizim

def baslik(slide, alt: str) -> None:
    sh = next(s for s in slide.shapes if s.name == "Title 2")
    p = sh.text_frame.paragraphs[0]
    for r in p.runs[1:-1]:
        r._r.getparent().remove(r._r)
    p.runs[0].text = ON_EK
    p.runs[-1].text = f" {alt}"


def mesaj_ekle(slide, kalip, metin: str) -> None:
    slide.shapes._spTree.append(copy.deepcopy(kalip))
    metin_degistir(slide.shapes[-1], metin)


def alt_baslik(slide, x, y, w, metin) -> None:
    kutu(slide, x, y, w, 0.3, metin, boyut=11, kalin=True)
    cizgi(slide, x, y + 0.32, x + w, y + 0.32, renk=MUREKKEP, kalinlik=0.75)


def bilgi_kutusu(slide, x, y, w, h, satirlar) -> None:
    yuvarlak_kutu(slide, x, y, w, h, "", dolgu=ACIK_ZEMIN, cizgi=None)
    kutu(slide, x + 0.15, y + 0.05, w - 0.3, h - 0.1, satirlar, boyut=9.5, dikey=MSO_ANCHOR.MIDDLE, hizala=PP_ALIGN.CENTER)


def kaynak_satiri(slide, metin: str, dipnot: str = "") -> None:
    if dipnot:
        kutu(slide, 0.55, 6.6, 9.8, 0.25, dipnot, boyut=7.5, italik=True, renk=GRI)
    kutu(slide, 0.55, 6.86, 9.8, 0.28, metin, boyut=8, italik=True)


def yigin_grafik(slide, x, y, w, h, kategoriler, seriler: list[tuple[str, list, str, str]], tur=XL_CHART_TYPE.COLUMN_STACKED,
                 bicim="#,##0", etiketli: set[str] = frozenset(), toplam_etiket: tuple[str, list[str]] | None = None,
                 gap=60, ters=False, lejant_boyut=8):
    cd = CategoryChartData(number_format=bicim)
    cd.categories = kategoriler
    for ad, degerler, _, _ in seriler:
        cd.add_series(ad, degerler)
    gf = slide.shapes.add_chart(tur, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(lejant_boyut)
    ch.font.size = Pt(8.5)
    pl = ch.plots[0]
    pl.gap_width = gap
    pl.overlap = 100
    for s, (ad, _, renk, yazi) in zip(pl.series, seriler):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(renk)
        if ad in etiketli:
            dl = s.data_labels
            dl.show_value = True
            dl.number_format = bicim
            dl.number_format_is_linked = False
            dl.font.size = Pt(8)
            dl.font.bold = True
            dl.font.color.rgb = rgb(yazi)
            dl.position = XL_LABEL_POSITION.CENTER
    if toplam_etiket:
        ad, metinler = toplam_etiket
        s = next(s for s, (a, *_r) in zip(pl.series, seriler) if a == ad)
        yazi = next(y_ for a, _, _, y_ in seriler if a == ad)
        for i, m in enumerate(metinler):
            d = s.points[i].data_label
            d.text_frame.text = m
            r = d.text_frame.paragraphs[0].runs[0]
            r.font.size = Pt(8.5)
            r.font.bold = True
            r.font.color.rgb = rgb(yazi)
            d.position = XL_LABEL_POSITION.INSIDE_END
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(8.5)
    ca.format.line.color.rgb = rgb("#BFC5CE")
    if ters:
        ca.reverse_order = True
    return ch


SIRA = ["Güneş", "Rüzgar", "Hidro", "Diğer yenilenebilir", "Nükleer", "Diğer", "Doğal gaz", "Kömür"]


def kat_yil(yillar) -> list[str]:
    return [str(y) if y <= 2025 else f"{y}*" for y in yillar]


# ------------------------------------------------------------------ slayt 1: kurulu güç

def slayt_1(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Kaynaklara Göre Kurulu Güç Gelişimi")
    k = v["kap"]
    t25, t50 = k.loc[2025, "Toplam"], k.loc[2050, "Toplam"]
    artis = k.loc[2050] - k.loc[2025]
    gunes_katki = artis["Güneş"] / artis["Toplam"]
    mesaj_ekle(slide, kalip,
               f"Dünya toplam kurulu gücü 2025 itibarıyla {tr(t25)} GW’a ulaşmıştır; IEA’nın Belirlenmiş Politikalar "
               f"Senaryosu’na göre 2050’de {tr(t50)} GW’a yükselmesi beklenmektedir. Bu artışın yaklaşık "
               f"%{tr(gunes_katki * 100)}{ek_iyelik_belirtme(gunes_katki * 100)} güneş enerjisi oluşturacak olup güneş, en hızlı büyüyen kaynaktır.")
    alt_baslik(slide, 0.55, 1.75, 4.6, "Kaynaklara Göre Dünya Toplam Kurulu Gücü (GW)")
    seriler = [(ad, [float(k.loc[y, ad]) for y in YILLAR], R[ad], YAZI[ad]) for ad in SIRA]
    yigin_grafik(slide, 0.45, 2.12, 6.55, 3.5, kat_yil(YILLAR), seriler, etiketli={"Güneş"},
                 toplam_etiket=("Kömür", [tr(float(k.loc[y, "Toplam"])) for y in YILLAR]), gap=55)

    x0 = 7.2
    alt_baslik(slide, x0, 1.75, 3.2, "Yıllık Bileşik Büyüme (YBBO)")
    satirlar = []
    for ad in ["Güneş", "Rüzgar", "Hidro", "Nükleer", "Doğal gaz", "Kömür", "Toplam"]:
        satirlar.append([ad, yz(ybbo(k.loc[2010, ad], k.loc[2025, ad], 15)), yz(ybbo(k.loc[2025, ad], k.loc[2050, ad], 25))])
    tablo(slide, x0, 2.2, [1.2, 1.0, 1.0], 0.3, ["Kaynak", "2010–25", "2025–50*"], satirlar, boyut=9,
          hizalar=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER])
    pay25, pay50 = k.loc[2025, "Güneş"] / t25, k.loc[2050, "Güneş"] / t50
    yuvarlak_kutu(slide, x0, 4.75, 3.2, 0.85,
                  [[("Öne çıkan kaynak: Güneş", {"kalin": True, "boyut": 10})],
                   [(f"Toplam kurulu güç içindeki payı 2025’te {yz(pay25, 0)}, 2050’de {yz(pay50, 0)}", {"boyut": 9})]],
                  dolgu=GUNES_VURGU, cizgi=R["Güneş"])

    tk = v["tk"]
    bilgi_kutusu(slide, 1.3, 5.95, 8.2, 0.6,
                 [[(f"2025 yılı itibarıyla Türkiye’nin toplam kurulu gücü {tr(tk['toplam_gw'], 1)} GW, güneş enerjisi kurulu "
                    f"gücü {tr(tk['gunes_gw'], 1)} GW’tır; ", {}),
                   (f"Türkiye, küresel güneş kurulu gücünün yaklaşık %{tr(tk['gunes_gw'] / k.loc[2025, 'Güneş'] * 100)}"
                    f"{ek_iyelik(tk['gunes_gw'] / k.loc[2025, 'Güneş'] * 100)}n{ek_yonelme(tk['gunes_gw'] / k.loc[2025, 'Güneş'] * 100)[-1]} "
                    f"sahiptir.", {"kalin": True})]])
    kaynak_satiri(slide, KAYNAK_WEO, "* Projeksiyon (STEPS). Diğer: petrol ve diğer fosil kaynaklar. Grafik etiketleri: güneş "
                                     "ve toplam kurulu güç.")


# ------------------------------------------------------------------ slayt 2: üretim payları

def slayt_2(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrik Üretiminde Kaynak Payları")
    u = v["ure"]
    pay = u[SIRA].div(u["Toplam"], axis=0)
    yen = u["Yenilenebilir"] / u["Toplam"]
    fos = (u["Kömür"] + u["Doğal gaz"] + u["Diğer"]) / u["Toplam"]
    mesaj_ekle(slide, kalip,
               f"Dünya elektrik üretiminde yenilenebilir enerjinin payı 2025’te {yz(yen[2025], 0)} iken 2050’de "
               f"{yz(yen[2050], 0)} seviyesine yükselmesi beklenmektedir. Güneşin payı aynı dönemde {yz(pay.loc[2025, 'Güneş'], 0)}{ek_den(p_(pay.loc[2025, 'Güneş']))} "
               f"{yz(pay.loc[2050, 'Güneş'], 0)}{ek_yonelme(p_(pay.loc[2050, 'Güneş']))} çıkarak güneş, en büyük elektrik kaynağı haline gelmektedir.")
    alt_baslik(slide, 0.55, 1.75, 5.0, "Dünya Elektrik Üretiminde Kaynak Payları (%)")
    seriler = [(ad, [float(pay.loc[y, ad]) * 100 for y in YILLAR], R[ad], YAZI[ad]) for ad in SIRA]
    ch = yigin_grafik(slide, 0.45, 2.12, 6.55, 3.6, kat_yil(YILLAR), seriler, tur=XL_CHART_TYPE.COLUMN_STACKED_100,
                      bicim='"%"0', etiketli={"Güneş", "Rüzgar", "Hidro", "Doğal gaz", "Kömür"}, gap=45)

    x0 = 7.2
    alt_baslik(slide, x0, 1.75, 3.2, "Özet göstergeler")
    satirlar = []
    for ad, seri in (("Toplam üretim (TWh)", None), ("Yenilenebilir payı", yen), ("Güneş payı", pay["Güneş"]),
                     ("Rüzgar payı", pay["Rüzgar"]), ("Fosil payı", fos)):
        if seri is None:
            satirlar.append([ad] + [tr(float(u.loc[y, "Toplam"])) for y in (2010, 2025, 2050)])
        else:
            satirlar.append([ad] + [yz(float(seri[y]), 0) for y in (2010, 2025, 2050)])
    tablo(slide, x0, 2.2, [1.4, 0.6, 0.6, 0.6], 0.32, ["", "2010", "2025", "2050*"], satirlar, boyut=8.5,
          hizalar=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER], sutun_dolgu={})
    yuvarlak_kutu(slide, x0, 4.3, 3.2, 0.85,
                  [[("Öne çıkan kaynak: Güneş", {"kalin": True, "boyut": 10})],
                   [(f"Güneş üretimi 2025–2050 arasında yılda ortalama "
                     f"{yz(ybbo(u.loc[2025, 'Güneş'], u.loc[2050, 'Güneş'], 25))} büyüyerek "
                     f"{tr(u.loc[2050, 'Güneş'])} TWh’e ulaşmaktadır.", {"boyut": 9})]],
                  dolgu=GUNES_VURGU, cizgi=R["Güneş"])
    tu = v["tu"]
    bilgi_kutusu(slide, 1.3, 5.9, 8.2, 0.65,
                 [[(f"2025 yılında Türkiye’nin elektrik üretimi {tr(tu['toplam_twh'], 1)} TWh olup, ", {}),
                   (f"yenilenebilir kaynakların payı %{tr(tu['yenilenebilir_pct'])}, güneşin payı %{tr(tu['gunes_pct'])} ",
                    {"kalin": True}),
                   ("düzeyinde gerçekleşmiştir.", {})]])
    kaynak_satiri(slide, KAYNAK_WEO, "* Projeksiyon (STEPS). Diğer: petrol ve diğer fosil kaynaklar.")


# ------------------------------------------------------------------ slayt 3: bölgeler

BOLGELER = [("China", "Çin"), ("United States", "ABD"), ("European Union", "Avrupa Birliği"), ("India", "Hindistan"),
            ("Japan", "Japonya"), ("Brazil", "Brezilya"), ("Southeast Asia", "Güneydoğu Asya"),
            ("Middle East", "Orta Doğu"), ("Russia", "Rusya"), ("Africa", "Afrika")]


def slayt_3(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Ülke ve Bölgelere Göre Elektrik Üretimi")
    b = v["bolge"]
    satirlar = []
    for kod, ad in [("Dünya", "Dünya")] + BOLGELER:
        r = b.loc[kod]
        top = float(r["Total"])
        gunes, ruzgar, yenil, nuk = float(r["Solar PV"]), float(r["Wind"]), float(r["Renewables"]), float(r["Nuclear"])
        satirlar.append({"ad": ad, "top": top, "Güneş": gunes / top, "Rüzgar": ruzgar / top,
                         "Diğer yenilenebilir": (yenil - gunes - ruzgar) / top, "Nükleer": nuk / top,
                         "Fosil ve diğer": (top - yenil - nuk) / top})
    tu = v["tu"]
    top = float(tu["toplam_twh"])
    satirlar.append({"ad": "Türkiye", "top": top, "Güneş": tu["gunes_twh"] / top, "Rüzgar": tu["ruzgar_jeotermal_twh"] / top,
                     "Diğer yenilenebilir": (tu["yenilenebilir_twh"] - tu["gunes_twh"] - tu["ruzgar_jeotermal_twh"]) / top,
                     "Nükleer": 0.0, "Fosil ve diğer": 1 - tu["yenilenebilir_twh"] / top})
    df = pd.DataFrame(satirlar)
    dunya = df.iloc[0]
    diger = df.iloc[1:-1].sort_values("Güneş", ascending=False)
    df = pd.concat([df.iloc[[0]], diger, df.iloc[[-1]]]).reset_index(drop=True)
    cin = df[df["ad"] == "Çin"].iloc[0]
    en_yuksek = diger.iloc[0]
    mesaj_ekle(slide, kalip,
               f"2025 yılında dünya elektrik üretiminin {yz(dunya['Güneş'], 0)}{ek_iyelik(p_(dunya['Güneş']))} güneşten, "
               f"{yz(dunya['Güneş'] + dunya['Rüzgar'] + dunya['Diğer yenilenebilir'], 0)}"
               f"{ek_iyelik(p_(dunya['Güneş'] + dunya['Rüzgar'] + dunya['Diğer yenilenebilir']))} yenilenebilir kaynaklardan "
               f"sağlanmıştır. Güneşin üretim payı {en_yuksek['ad']} ({yz(en_yuksek['Güneş'], 0)}) ve Çin’de "
               f"({yz(cin['Güneş'], 0)}) öne çıkarken, Türkiye’de {yz(df.iloc[-1]['Güneş'], 0)} seviyesindedir.")
    alt_baslik(slide, 0.55, 1.75, 6.0, "Elektrik Üretiminin Kaynaklara Göre Dağılımı (2025, %)")
    kat = [f"{r.ad} ({tr(r.top)} TWh)" for r in df.itertuples()]
    kaynaklar = ["Güneş", "Rüzgar", "Diğer yenilenebilir", "Nükleer", "Fosil ve diğer"]
    renk = {**R, "Fosil ve diğer": "#2B2B2B"}
    yazi = {**YAZI, "Fosil ve diğer": "#FFFFFF"}
    seriler = [(ad, [float(x) * 100 for x in df[ad]], renk[ad], yazi[ad]) for ad in kaynaklar]
    yigin_grafik(slide, 0.45, 2.12, 9.95, 4.1, kat, seriler, tur=XL_CHART_TYPE.BAR_STACKED_100, bicim='"%"0',
                 etiketli={"Güneş", "Rüzgar", "Diğer yenilenebilir", "Fosil ve diğer"}, gap=40, ters=True)
    kaynak_satiri(slide, "Kaynak: IEA - World Energy Outlook 2026 (2025 gerçekleşen); Türkiye: TEİAŞ (2025).",
                  "Ülkeler güneş payına göre sıralanmıştır. Türkiye’de rüzgâr ve jeotermal birlikte gösterilmiştir. "
                  "Fosil ve diğer: kömür, doğal gaz, petrol ve diğer.")


# ------------------------------------------------------------------ slayt 4: yatırım kategorileri

YAT_RENK = {"Fosil yakıtlar": "#2B2B2B", "Güneş": R["Güneş"], "Rüzgar": R["Rüzgar"], "Diğer yenilenebilir": "#7FB3D5",
            "Nükleer": R["Nükleer"], "Elektrik şebekeleri": "#1F6670", "Batarya depolama": "#5BC0BE",
            "Enerji verimliliği": "#A3C9A8", "Diğer": "#C9C9C9"}
YAT_YAZI = {"Fosil yakıtlar": "#FFFFFF", "Güneş": MUREKKEP, "Rüzgar": "#FFFFFF", "Diğer yenilenebilir": MUREKKEP,
            "Nükleer": "#FFFFFF", "Elektrik şebekeleri": "#FFFFFF", "Batarya depolama": MUREKKEP,
            "Enerji verimliliği": MUREKKEP, "Diğer": MUREKKEP}


def _yatirim_kategorileri(p: pd.DataFrame) -> pd.DataFrame:
    """Örtüşmeyen kategoriler: yakıt arzı, yenilenebilir (güneş, rüzgar, diğer), nükleer, şebeke, depolama, verimlilik, diğer."""
    t = pd.DataFrame({
        "Güneş": p["Güneş"], "Rüzgar": p["Rüzgar"],
        "Diğer yenilenebilir": p["Yenilenebilir elektrik"] - p["Güneş"] - p["Rüzgar"],
        "Nükleer": p["Nükleer"], "Elektrik şebekeleri": p["Elektrik şebekeleri"], "Batarya depolama": p["Batarya depolama"],
        "Enerji verimliliği": p["Enerji verimliliği"], "Fosil yakıtlar": p["Yakıtlar"]})
    t["Diğer"] = p["Toplam"] - t.sum(axis=1)
    t["Toplam"] = p["Toplam"]
    t["Temiz enerji"] = p["Temiz enerji"]
    return t


def slayt_4(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Küresel Enerji Yatırımlarının Gelişimi")
    y = v["yat"]
    p = y[y["bolge"] == "World"].pivot_table(index="yil", columns="kategori", values="deger")
    t = _yatirim_kategorileri(p)
    yillar = list(t.index)
    a, b = yillar[0], yillar[-1]
    n = b - a
    temiz_pay = t.loc[b, "Temiz enerji"] / t.loc[b, "Toplam"]
    mesaj_ekle(slide, kalip,
               f"Küresel enerji yatırımları {a}–{b} döneminde yılda ortalama {yz(ybbo(t.loc[a, 'Toplam'], t.loc[b, 'Toplam'], n))} "
               f"artarak {tr(t.loc[b, 'Toplam'])} milyar dolara ulaşmış, temiz enerjinin payı {yz(temiz_pay, 0)}{ek_yonelme(p_(temiz_pay))} yükselmiştir. "
               f"Güneş yatırımları aynı dönemde yaklaşık {tr(t.loc[b, 'Güneş'] / t.loc[a, 'Güneş'], 1)} katına çıkarak elektrik "
               f"üretimindeki en büyük yatırım kalemi haline gelmiştir.")
    alt_baslik(slide, 0.55, 1.75, 5.6, "Küresel Enerji Yatırımları, Kategorilere Göre (Milyar Dolar)")
    sira = ["Güneş", "Rüzgar", "Diğer yenilenebilir", "Nükleer", "Elektrik şebekeleri", "Batarya depolama",
            "Enerji verimliliği", "Diğer", "Fosil yakıtlar"]
    seriler = [(ad, [float(t.loc[yy, ad]) for yy in yillar], YAT_RENK[ad], YAT_YAZI[ad]) for ad in sira]
    yigin_grafik(slide, 0.45, 2.12, 6.75, 3.95, [str(yy) for yy in yillar], seriler, etiketli={"Güneş"},
                 toplam_etiket=("Fosil yakıtlar", [tr(float(t.loc[yy, "Toplam"])) for yy in yillar]), gap=45,
                 lejant_boyut=7.5)
    x0 = 7.4
    alt_baslik(slide, x0, 1.75, 3.0, f"YBBO ({a}–{b})")
    satirlar = [[ad, tr(float(t.loc[a, ad])), tr(float(t.loc[b, ad])), yz(ybbo(t.loc[a, ad], t.loc[b, ad], n))]
                for ad in ("Toplam", "Temiz enerji", "Fosil yakıtlar", "Güneş", "Rüzgar", "Elektrik şebekeleri")]
    tablo(slide, x0, 2.2, [1.15, 0.6, 0.6, 0.65], 0.3, ["", str(a), str(b), "YBBO"], satirlar, boyut=8.5,
          hizalar=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT])
    yuvarlak_kutu(slide, x0, 4.45, 3.0, 1.05,
                  [[("Öne çıkan kaynak: Güneş", {"kalin": True, "boyut": 10})],
                   [(f"{b}’te güneş yatırımları {tr(t.loc[b, 'Güneş'])} milyar dolar; toplam enerji yatırımlarının "
                     f"{yz(t.loc[b, 'Güneş'] / t.loc[b, 'Toplam'], 0)}{ek_iyelik(p_(t.loc[b, 'Güneş'] / t.loc[b, 'Toplam']))}, "
                     f"yenilenebilir elektrik yatırımlarının "
                     f"{yz(p.loc[b, 'Güneş'] / p.loc[b, 'Yenilenebilir elektrik'], 0)}"
                     f"{ek_iyelik(p_(p.loc[b, 'Güneş'] / p.loc[b, 'Yenilenebilir elektrik']))}.", {"boyut": 9})]],
                  dolgu=GUNES_VURGU, cizgi=R["Güneş"])
    kaynak_satiri(slide, KAYNAK_WEI, "Fosil yakıtlar: petrol, doğal gaz ve kömür arzı ile düşük emisyonlu yakıtlar. Diğer: "
                                     "fosil yakıtlı elektrik üretimi, nihai kullanım ve diğer harcamalar. Grafik etiketleri: "
                                     "güneş ve toplam.")


# ------------------------------------------------------------------ slayt 5: bölgeler

BOLGE_YAT = [("China", "Çin"), ("Asia Pacific", "Asya Pasifik (Çin hariç)"), ("North America", "Kuzey Amerika"),
             ("Europe", "Avrupa"), ("Middle East", "Orta Doğu"), ("Eurasia", "Avrasya"),
             ("Central and South America", "Orta ve Güney Amerika"), ("Africa", "Afrika")]


def slayt_5(slide, v, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Bölgelere Göre Enerji Yatırımları")
    y = v["yat"]
    yil = int(y["yil"].max())
    p = y[y["yil"] == yil].pivot_table(index="bolge", columns="kategori", values="deger")
    p.loc["Asia Pacific"] = p.loc["Asia Pacific"] - p.loc["China"]
    satir = []
    for kod, ad in BOLGE_YAT:
        r = p.loc[kod]
        satir.append({"ad": ad, "Güneş": r["Güneş"], "Rüzgar": r["Rüzgar"],
                      "Diğer temiz enerji": r["Temiz enerji"] - r["Güneş"] - r["Rüzgar"],
                      "Fosil yakıtlar": r["Fosil yakıtlar"], "Diğer": r["Toplam"] - r["Temiz enerji"] - r["Fosil yakıtlar"],
                      "Toplam": r["Toplam"], "Temiz": r["Temiz enerji"]})
    df = pd.DataFrame(satir).sort_values("Toplam", ascending=False).reset_index(drop=True)
    dunya = p.loc["World"]
    cin = df[df["ad"] == "Çin"].iloc[0]
    asya = cin["Toplam"] + df[df["ad"].str.startswith("Asya")].iloc[0]["Toplam"]
    gunes_asya = cin["Güneş"] + df[df["ad"].str.startswith("Asya")].iloc[0]["Güneş"]
    mesaj_ekle(slide, kalip,
               f"{yil} yılında küresel enerji yatırımlarının {yz(asya / dunya['Toplam'], 0)}{ek_iyelik(p_(asya / dunya['Toplam']))} "
               f"Asya-Pasifik bölgesinde "
               f"gerçekleşmiştir; yalnızca Çin {tr(cin['Toplam'])} milyar dolar ile toplamın {yz(cin['Toplam'] / dunya['Toplam'], 0)}"
               f"{ek_iyelik_belirtme(p_(cin['Toplam'] / dunya['Toplam']))} oluşturmaktadır. Güneş yatırımlarında bölgenin payı "
               f"{yz(gunes_asya / dunya['Güneş'], 0)}{ek_dir(p_(gunes_asya / dunya['Güneş']))}.")
    alt_baslik(slide, 0.55, 1.75, 5.6, f"Bölgelere Göre Enerji Yatırımları ({yil}, Milyar Dolar)")
    sira = ["Güneş", "Rüzgar", "Diğer temiz enerji", "Diğer", "Fosil yakıtlar"]
    renk = {"Güneş": R["Güneş"], "Rüzgar": R["Rüzgar"], "Diğer temiz enerji": "#7FB3D5", "Diğer": "#C9C9C9",
            "Fosil yakıtlar": "#2B2B2B"}
    yazi = {"Güneş": MUREKKEP, "Rüzgar": "#FFFFFF", "Diğer temiz enerji": MUREKKEP, "Diğer": MUREKKEP,
            "Fosil yakıtlar": "#FFFFFF"}
    seriler = [(ad, [float(x) for x in df[ad]], renk[ad], yazi[ad]) for ad in sira]
    kat = [f"{r.ad}  ({tr(r.Toplam)})" for r in df.itertuples()]
    yigin_grafik(slide, 0.45, 2.12, 6.75, 4.0, kat, seriler, tur=XL_CHART_TYPE.BAR_STACKED, etiketli={"Güneş"},
                 gap=40, ters=True)
    x0 = 7.4
    alt_baslik(slide, x0, 1.75, 3.0, "Temiz enerjinin payı")
    satirlar = [[r.ad.replace(" (Çin hariç)", "*"), yz(r.Temiz / r.Toplam, 0), yz(r.Güneş / r.Toplam, 0)] for r in df.itertuples()]
    satirlar.append(["Dünya", yz(dunya["Temiz enerji"] / dunya["Toplam"], 0), yz(dunya["Güneş"] / dunya["Toplam"], 0)])
    tablo(slide, x0, 2.2, [1.6, 0.7, 0.7], 0.27, ["Bölge", "Temiz", "Güneş"], satirlar, boyut=8.5, kalin_son=False,
          hizalar=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER], sutun_dolgu={2: GUNES_VURGU})
    kaynak_satiri(slide, KAYNAK_WEI, "* Asya Pasifik (Çin hariç). Tablo: bölge yatırımları içinde temiz enerji ve güneş "
                                     "yatırımlarının payı. Diğer: temiz enerji ve fosil yakıt arzı dışındaki harcamalar.")


def uret(cikti: Path, sablon: Path = VARSAYILAN_SABLON) -> Path:
    v = veri()
    prs = Presentation(str(sablon))
    sl = list(prs.slides)
    kalip = copy.deepcopy(next(s for s in sl[11].shapes if s.name == "TextBox 3")._element)
    secili = (3, 4, 5, 12, 13)  # başlık biçimi bu slaytlardan alınır; içerik tamamen yeniden çizilir
    lst = prs.slides._sldIdLst
    for i, sld in reversed(list(enumerate(list(lst), start=1))):
        if i not in secili:
            prs.part.drop_rel(sld.rId)
            lst.remove(sld)
    for slide, f in zip(prs.slides, (slayt_1, slayt_2, slayt_3, slayt_4, slayt_5)):
        f(slide, v, kalip)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(cikti))
    return cikti


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", type=Path, default=KOK / "cikti" / "Dunya_Enerji_Sektoru_2026-11.pptx")
    a = ap.parse_args()
    print("Yazıldı:", uret(a.cikti))


if __name__ == "__main__":
    main()
