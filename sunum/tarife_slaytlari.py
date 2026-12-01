"""EPDK elektrik tarifeleri: 2 slaytlık grafiksel sunum.

Ana sunum şablonunun 'Fiyatlandırma Mekanizmaları' slaytlarından başlık biçimi alınır, içerik yeniden çizilir.
Veri: data/tarife.csv (enerji bedelleri) ve data/tarife_dagitim.csv (dağıtım, güç, reaktif bedelleri),
4 Nisan 2026'dan itibaren geçerli, vergiler hariç. Gösterge kur: EPİAŞ PTF TL/USD oranı (data/ptf_gunluk.csv).

Kullanım:
    PYTHONPATH=. python sunum/tarife_slaytlari.py [--cikti sunum/cikti/EPDK_Tarifeleri_2026-11.pptx]
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from config import DATA_DIR
from src.energyatlas import data
from sunum.depolama_slaytlari import (GRI, LACI, MUREKKEP, cizgi, kutu, metin_degistir, rgb, temizle,
                                      yuvarlak_kutu)
from sunum.uret import VARSAYILAN_SABLON, tr

KOK = Path(__file__).resolve().parent
OG = "#1B3A57"      # orta gerilim
AG = "#2A9D8F"      # alçak gerilim
DAGITIM = "#9FB3C8"
GUNDUZ, PUANT, GECE = "#F4A261", "#C0392B", "#264653"
KAYNAK = ("Kaynak: EPDK, elektrik faturalarına esas tarife tabloları (4 Nisan 2026'dan itibaren geçerli, "
          "vergiler hariç).")

KISA = {
    "Kamu ve Özel Hizmetler ile Diğer": "Kamu ve özel hizmetler",
    "Kamu ve Özel Hizmetler ile Diğer (30 kWh/gün ve altı)": "Kamu ve özel hiz. (≤30 kWh/gün)",
    "Kamu ve Özel Hizmetler ile Diğer (30 kWh/gün üstü)": "Kamu ve özel hiz. (>30 kWh/gün)",
    "Mesken (8 kWh/gün ve altı)": "Mesken (≤8 kWh/gün)",
    "Mesken (8 kWh/gün üstü)": "Mesken (>8 kWh/gün)",
    "Şehit Aileleri ve Muharip Malul Gaziler": "Şehit aileleri ve gaziler",
    "Tarımsal Faaliyetler": "Tarımsal faaliyetler",
}


def kisa(ad: str) -> str:
    return KISA.get(ad, ad)


def veri() -> dict:
    t = data.tarife()
    d = pd.read_csv(Path(DATA_DIR) / "tarife_dagitim.csv", encoding="utf-8-sig")
    g = data.ptf_gunluk()
    son_ay = g[g["tarih"].dt.to_period("M") == g["tarih"].max().to_period("M")]
    kur = float((son_ay["tl_ort"] * son_ay["saat_sayisi"]).sum() / (son_ay["usd_ort"] * son_ay["saat_sayisi"]).sum())
    return {"t": t, "d": d, "kur": kur, "kur_ay": g["tarih"].max().strftime("%m.%Y")}


def baslik(slide, alt: str) -> None:
    sh = next(s for s in slide.shapes if s.name == "Title 2")
    runs = sh.text_frame.paragraphs[0].runs
    runs[-1].text = f" {alt}"


def yatay_yigin(slide, x, y, w, h, kategoriler, seriler, renkler, birim_fmt='#,##0.0', etiket=True, gap=45):
    cd = CategoryChartData(number_format=birim_fmt)
    cd.categories = kategoriler
    for ad, degerler in seriler:
        cd.add_series(ad, degerler)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(8)
    ch.font.size = Pt(8)
    ch.font.color.rgb = rgb(MUREKKEP)
    pl = ch.plots[0]
    pl.gap_width = gap
    pl.overlap = 100
    for s, renk in zip(pl.series, renkler):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(renk)
        if etiket:
            s.data_labels.show_value = True
            s.data_labels.number_format = '#,##0.0'
            s.data_labels.number_format_is_linked = False
            s.data_labels.font.size = Pt(7.5)
            s.data_labels.font.color.rgb = rgb("#FFFFFF")
            s.data_labels.position = XL_LABEL_POSITION.CENTER
    ch.has_title = False
    ca = ch.category_axis
    ca.reverse_order = True
    ca.tick_labels.font.size = Pt(8)
    ca.format.line.color.rgb = rgb("#BFC5CE")
    va = ch.value_axis
    va.visible = False
    va.has_major_gridlines = False
    return gf


def slayt_a(slide, v) -> None:
    """Tüm abone grupları: tek zamanlı enerji + dağıtım bedeli; çok zamanlı profil; üretici bedelleri."""
    k = temizle(slide, ("Title 2", "TextBox 3"))
    baslik(slide, "EPDK Elektrik Tarifeleri (1/2)")
    t, d = v["t"], v["d"]
    m = t.merge(d, on=["baglanti", "grup"], how="left")
    sec = [("AG Tek Terim", "Mesken (8 kWh/gün üstü)"), ("AG Tek Terim", "Mesken (8 kWh/gün ve altı)"),
           ("AG Tek Terim", "Sanayi"), ("AG Tek Terim", "Kamu ve Özel Hizmetler ile Diğer (30 kWh/gün üstü)"),
           ("AG Tek Terim", "Tarımsal Faaliyetler"), ("OG Tek Terim", "Sanayi"),
           ("OG Tek Terim", "Kamu ve Özel Hizmetler ile Diğer"), ("OG Çift Terim", "Sanayi"),
           ("İletim Sistemi", "Tüm kullanıcılar")]
    satirlar = [m[(m.baglanti == b) & (m.grup == g_)].iloc[0] for b, g_ in sec]
    enerji = [float(r["tek_zamanli"]) for r in satirlar]
    dag = [None if pd.isna(r["dagitim_bedeli"]) else float(r["dagitim_bedeli"]) for r in satirlar]
    top = [e + (dd or 0.0) for e, dd in zip(enerji, dag)]
    bag_kisa = {"AG Tek Terim": "AG", "OG Tek Terim": "OG", "OG Çift Terim": "OG çift t.", "İletim Sistemi": "İletim"}
    kat = [f"{bag_kisa[r['baglanti']]} · {kisa(r['grup'])} = {tr(tt, 1)}" for r, tt in zip(satirlar, top)]

    mesken = satirlar[0]
    sanayi_og = satirlar[7]
    t_ = t.dropna(subset=["gece"])
    oranlar = (t_["puant"] / t_["gece"])
    metin_degistir(k["TextBox 3"],
                   f"Tek zamanlı birim bedel (enerji + dağıtım) AG meskende {tr(top[0], 1)}, OG çift terimli sanayide "
                   f"{tr(top[7], 1)} kr/kWh'tir. Çok zamanlı tarifede puant, gece bedelinin "
                   f"{tr(oranlar.min(), 1)}–{tr(oranlar.max(), 1)} katıdır.")

    kutu(slide, 0.45, 1.58, 5.6, 0.26, "Tek zamanlı birim bedel: enerji + dağıtım (kr/kWh)", boyut=10.5, kalin=True)
    yatay_yigin(slide, 0.35, 1.8, 5.75, 3.87, kat, [("Enerji bedeli", enerji), ("Dağıtım bedeli", dag)], [LACI, DAGITIM])

    # sağ üst: çok zamanlı profil
    x0 = 6.3
    kutu(slide, x0, 1.58, 4.2, 0.26, "Çok zamanlı enerji bedeli (kr/kWh)", boyut=10.5, kalin=True)
    prof = [("OG Çift Terim", "Sanayi", "OG Sanayi"), ("OG Çift Terim", "Kamu ve Özel Hizmetler ile Diğer", "OG Kamu"),
            ("AG Tek Terim", "Mesken (8 kWh/gün üstü)", "AG Mesken"), ("AG Tek Terim", "Tarımsal Faaliyetler", "AG Tarım")]
    pr = [t[(t.baglanti == b) & (t.grup == g_)].iloc[0] for b, g_, _ in prof]
    cd = CategoryChartData(number_format="#,##0")
    cd.categories = [ad for _, _, ad in prof]
    for ad, kol in (("Gündüz", "gunduz"), ("Puant", "puant"), ("Gece", "gece")):
        cd.add_series(ad, [float(r[kol]) for r in pr])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x0 - 0.05), Inches(1.8), Inches(4.3), Inches(2.37), cd)
    ch = gf.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(8)
    ch.font.size = Pt(8)
    pl = ch.plots[0]
    pl.gap_width = 60
    pl.overlap = -5
    for s, renk in zip(pl.series, (GUNDUZ, PUANT, GECE)):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(renk)
        s.data_labels.show_value = True
        s.data_labels.font.size = Pt(6.5)
        s.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        s.data_labels.number_format = "#,##0"
        s.data_labels.number_format_is_linked = False
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.has_title = False
    ch.category_axis.tick_labels.font.size = Pt(8)
    oran = [float(r["puant"]) / float(r["gece"]) for r in pr]
    kutu(slide, x0, 4.18, 4.2, 0.22, "Puant / gece: " + " · ".join(f"{ad} {tr(o, 1)}x" for (_, _, ad), o in zip(prof, oran)),
         boyut=7.5, renk=GRI, italik=True, hizala=PP_ALIGN.CENTER)

    # sağ alt: üretici ve diğer bedeller
    kutu(slide, x0, 4.45, 4.2, 0.26, "Üreticiler: dağıtım sistemi kullanım bedeli (kr/kWh)", boyut=10, kalin=True)
    uret = d[d.baglanti == "Üretici"]
    for i, r in enumerate(uret.itertuples()):
        xx = x0 + (i % 2) * 2.12
        yy = 4.75 + (i // 2) * 0.5
        yuvarlak_kutu(slide, xx, yy, 2.02, 0.42, [[(tr(r.dagitim_bedeli, 2), {"kalin": True, "boyut": 11})],
                                                  [(r.grup, {"boyut": 7.5, "renk": GRI})]],
                      dolgu="#F4F6F9", cizgi="#C9D1DB", cizgi_kalinlik=0.75)
    reaktif = float(d["reaktif_bedeli"].dropna().iloc[0])
    guc_sanayi = float(d[(d.baglanti == "OG Çift Terim") & (d.grup == "Sanayi")]["guc_bedeli"].iloc[0])
    guc_uretici = float(uret[uret.grup == "Çift Terimli Üretici"]["guc_bedeli"].iloc[0])
    kutu(slide, x0, 5.78, 4.2, 0.45,
         [f"Reaktif enerji bedeli: {tr(reaktif, 2)} kr/kVArh (tüm gruplarda aynı).",
          f"Güç bedeli: OG çift terimli sanayi {tr(guc_sanayi, 2)}, çift terimli üretici {tr(guc_uretici, 2)} kr/kW/ay."],
         boyut=7.5, renk=GRI)

    kutu(slide, 0.45, 5.72, 5.6, 0.5,
         ["Dağıtım bedeli, görevli tedarik şirketinden enerji alan tüketiciler ve dağıtım sistemi kullanıcıları için "
          "uygulanır; iletim sistemi kullanıcıları dağıtım bedeli ödemez.",
          "AG: alçak gerilim · OG: orta gerilim. Kısaltılmış grup adları EPDK tablosundaki abone gruplarına karşılık gelir."],
         boyut=7.5, renk=GRI, italik=True)
    kutu(slide, 0.45, 6.86, 9.5, 0.28, KAYNAK, boyut=8, kalin=False, renk=MUREKKEP, italik=True)


def slayt_b(slide, v, mesaj_sablonu) -> None:
    """Lisanssız üretim: bağlantı tipine göre tek zamanlı enerji bedeli (ihtiyaç fazlası gelir hesabı)."""
    temizle(slide, ("Title 2",))
    baslik(slide, "EPDK Elektrik Tarifeleri (2/2)")
    el = copy.deepcopy(mesaj_sablonu._element)
    slide.shapes._spTree.append(el)
    mesaj = slide.shapes[-1]
    metin_degistir(mesaj, "Lisanssız elektrik üretiminde ihtiyaç fazlası elektrik üretimi için gelir hesaplamasında "
                          "abonenin/tesisin bağlantı tipi ve abone grubundaki tek zamanlı EPDK tarifesi uygulanmaktadır. "
                          "Tarifeler EPDK tarafından belirli periyotlarda değerlendirilerek değiştirilmektedir.")
    t = v["t"]
    kur = v["kur"]
    og = t[t.baglanti == "OG Tek Terim"].sort_values("tek_zamanli", ascending=False)
    ag = t[t.baglanti == "AG Tek Terim"].sort_values("tek_zamanli", ascending=False)

    for x0, ad, df, renk in ((0.45, "OG Tek Terim", og, OG), (5.55, "AG Tek Terim", ag, AG)):
        yuvarlak_kutu(slide, x0, 1.8, 4.85, 0.34, [[(ad, {"kalin": True, "boyut": 11, "renk": "#FFFFFF"}),
                                                     ("  (orta gerilim)" if ad.startswith("OG") else "  (alçak gerilim)",
                                                      {"boyut": 9, "renk": "#FFFFFF"})]],
                      dolgu=renk, cizgi=None, sekil=MSO_SHAPE.RECTANGLE)
        cd = CategoryChartData(number_format="#,##0.00")
        cd.categories = [kisa(g_) for g_ in df["grup"]]
        cd.add_series("Tek zamanlı enerji bedeli (kr/kWh)", [float(x) for x in df["tek_zamanli"]])
        n = len(df)
        h = 0.34 * n + 0.15
        gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x0 - 0.05), Inches(2.2), Inches(4.95), Inches(h), cd)
        ch = gf.chart
        ch.has_legend = False
        ch.has_title = False
        ch.font.size = Pt(8.5)
        pl = ch.plots[0]
        pl.gap_width = 45
        s = pl.series[0]
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(renk)
        s.data_labels.show_value = True
        s.data_labels.number_format = "#,##0.00"
        s.data_labels.number_format_is_linked = False
        s.data_labels.font.size = Pt(8)
        s.data_labels.font.bold = True
        s.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        ch.category_axis.reverse_order = True
        ch.category_axis.tick_labels.font.size = Pt(8.5)
        ch.category_axis.format.line.color.rgb = rgb("#BFC5CE")
        ch.value_axis.visible = False
        ch.value_axis.has_major_gridlines = False
        ch.value_axis.maximum_scale = 560
        ch.value_axis.minimum_scale = 0
        for i, val in enumerate(df["tek_zamanli"]):  # etiket: kr/kWh ve gösterge USD/MWh
            tf = s.points[i].data_label.text_frame
            tf.text = ""
            p = tf.paragraphs[0]
            r1 = p.add_run()
            r1.text = tr(float(val), 2)
            r1.font.size = Pt(8.5)
            r1.font.bold = True
            r1.font.color.rgb = rgb(MUREKKEP)
            r2 = p.add_run()
            r2.text = f"\u00a0\u00a0≈{tr(float(val) * 10 / kur, 1)}\u00a0$/MWh"
            r2.font.size = Pt(7.5)
            r2.font.color.rgb = rgb(GRI)
            s.points[i].data_label.position = XL_LABEL_POSITION.OUTSIDE_END
            tf._txBody.find(qn("a:bodyPr")).set("wrap", "none")

    # alt bilgi kutuları
    ag_san = float(ag[ag.grup == "Sanayi"]["tek_zamanli"].iloc[0])
    ptf_10a = 44.7406
    yuvarlak_kutu(slide, 0.45, 5.12, 4.85, 0.78,
                  [[("Örnek: AG sanayi aboneliğine bağlı lisanssız GES", {"kalin": True, "boyut": 9.5})],
                   [(f"İhtiyaç fazlası {tr(ag_san, 2)} kr/kWh ≈ {tr(ag_san * 10 / kur, 1)} USD/MWh; "
                     f"2026 Ocak–Ekim PTF ortalaması {tr(ptf_10a, 1)} USD/MWh.", {"boyut": 9})]],
                  dolgu="#F4F6F9", cizgi="#C9D1DB", cizgi_kalinlik=0.75)
    en_dusuk = ag.iloc[-1]
    yuvarlak_kutu(slide, 5.55, 5.12, 4.85, 0.78,
                  [[("Sosyal tarifeler", {"kalin": True, "boyut": 9.5})],
                   [(f"Mesken (≤8 kWh/gün) {tr(float(ag[ag.grup == 'Mesken (8 kWh/gün ve altı)']['tek_zamanli'].iloc[0]), 2)} "
                     f"ve {kisa(en_dusuk['grup']).lower()} {tr(float(en_dusuk['tek_zamanli']), 2)} kr/kWh ile en düşük "
                     f"bedellerdir.", {"boyut": 9})]],
                  dolgu="#F4F6F9", cizgi="#C9D1DB", cizgi_kalinlik=0.75)
    kutu(slide, 0.45, 6.0, 9.95, 0.6,
         ["AG: Alçak gerilim · OG: Orta gerilim. OG çift terimli abonelerin enerji bedelleri OG tek terimle aynıdır.",
          f"USD/MWh karşılığı gösterge niteliğindedir: {v['kur_ay']} ayı EPİAŞ PTF ortalamalarından türetilen kur "
          f"({tr(kur, 2)} TL/USD) ile çevrilmiştir. 1 kr/kWh = 10 TL/MWh."],
         boyut=7.5, renk=GRI, italik=True)
    kutu(slide, 0.45, 6.86, 9.5, 0.28, KAYNAK, boyut=8, renk=MUREKKEP, italik=True)


def uret(cikti: Path, sablon: Path = VARSAYILAN_SABLON) -> Path:
    v = veri()
    prs = Presentation(str(sablon))
    sl = list(prs.slides)
    a, b = sl[11], sl[12]  # PTF ve YEKDEM slaytları: başlık biçimi için
    mesaj = next(s for s in a.shapes if s.name == "TextBox 3")
    mesaj_kopya = copy.deepcopy(mesaj._element)
    lst = prs.slides._sldIdLst
    for i, sld in reversed(list(enumerate(list(lst), start=1))):
        if i not in (12, 13):
            prs.part.drop_rel(sld.rId)
            lst.remove(sld)
    slayt_a(a, v)

    class _Kalip:
        _element = mesaj_kopya
    slayt_b(b, v, _Kalip)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(cikti))
    return cikti


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", type=Path, default=KOK / "cikti" / "EPDK_Tarifeleri_2026-11.pptx")
    a = ap.parse_args()
    print("Yazıldı:", uret(a.cikti))


if __name__ == "__main__":
    main()
