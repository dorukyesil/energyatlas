"""Elektrik depolama piyasası: 4 slaytlık güncel sunum (yeniden tasarlanmış).

Ana sunum şablonundaki 7-10. slaytların (ön lisanslar 1/3-3/3, işletmedeki depolama) başlıkları, ana mesaj
kutuları, logoları ve ikonları korunur; grafikler, haritalar ve tablolar güncel EPDK listelerinden yeniden çizilir.

Veri: data/epdk_onlisans.csv ve data/epdk_lisans.csv (veri kitabındaki Girdi_Onlisans / Girdi_Lisans ile aynı liste).
Kullanım:
    PYTHONPATH=. python sunum/depolama_slaytlari.py [--cikti sunum/cikti/Depolama_Piyasasi_<tarih>.pptx]
"""

from __future__ import annotations

import argparse
import copy
import io
import math
import re
import tempfile
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from src.energyatlas import data
from sunum.uret import VARSAYILAN_SABLON, ek_iyelik_tamlayan, tr

KOK = Path(__file__).resolve().parent
SLAYTLAR = (7, 8, 9, 10)  # şablondaki depolama slaytları

GES = "#E8B317"   # güneş sarı (theme.kaynak_rengi)
RES = "#2E8B57"   # rüzgar yeşil
GES_ACIK = "#FFF2CC"
RES_ACIK = "#DCEFE3"
LACI = "#002060"
MUREKKEP = "#1B2A3A"
GRI = "#6B6B6B"
BOS_IL = "#E4E4E4"
ZEMIN = "#FAF8F3"
KAYNAK_METNI = "Kaynak: EPDK"

FIRMALAR = [("Kalyon", "KALYON"), ("Entek", "ENTEK"), ("Aksa", "AKSA"), ("Enerjisa", "ENERJİSA")]


# ------------------------------------------------------------------ yardımcılar

def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h.lstrip("#"))


def karistir(a: str, b: str, t: float) -> str:
    """a'dan b'ye t oranında doğrusal renk geçişi."""
    a_, b_ = [tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) for h in (a, b)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a_, b_))


def ek_iyelik(n: float) -> str:
    """'%74’ü', '%69’u', '%62’si' gibi 3. tekil iyelik eki."""
    k = ek_iyelik_tamlayan(n)  # ’inin / ’sinin
    return k[:3] if k[1] == "s" else k[:2]


def ek_iyelik_belirtme(n: float) -> str:
    """'%54’ünü', '%62’sini' gibi iyelik + belirtme eki."""
    e = ek_iyelik(n)
    return e + "n" + e[-1]


def kisa_sirket(ad: str) -> str:
    s = " ".join(str(ad).split())
    s = s.replace("ANONİM ŞİRKETİ", "A.Ş.").replace("ELEKTRİKÜRETİM", "ELEKTRİK ÜRETİM")
    s = re.sub(r"\bA\.?Ş\.?$", "A.Ş.", s)
    s = re.sub(r"\bAŞ$", "A.Ş.", s)
    return s


def _r_idler(el) -> set[str]:
    ids = set()
    for e in el.iter():
        for k, v in e.attrib.items():
            if k.startswith("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"):
                ids.add(v)
    return ids


def sekil_sil(slide, sh) -> None:
    ids = _r_idler(sh._element)
    sh._element.getparent().remove(sh._element)
    for r in ids:
        try:
            slide.part.drop_rel(r)
        except KeyError:
            pass


def resim_blob(sh) -> tuple[bytes, int, int]:
    return sh.image.blob, sh.width, sh.height


def metin_degistir(sh, metin: str) -> None:
    """Kutudaki ilk paragrafın ilk çalıştırmasının biçimini koruyarak tüm metni değiştirir."""
    tf = sh.text_frame
    p0 = tf.paragraphs[0]
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    runs = p0.runs
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    runs[0].text = metin


def kutu(slide, x, y, w, h, metin="", boyut=10, kalin=False, renk=MUREKKEP, hizala=PP_ALIGN.LEFT,
         dikey=MSO_ANCHOR.TOP, italik=False, sarmal=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = sarmal
    tf.vertical_anchor = dikey
    for kenar in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, kenar, Inches(0.02))
    satirlar = metin if isinstance(metin, list) else [metin]
    for i, satir in enumerate(satirlar):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = hizala
        parcalar = satir if isinstance(satir, list) else [(satir, {})]
        for parca, ozel in parcalar:
            r = p.add_run()
            r.text = parca
            f = r.font
            f.size = Pt(ozel.get("boyut", boyut))
            f.bold = ozel.get("kalin", kalin)
            f.italic = ozel.get("italik", italik)
            f.color.rgb = rgb(ozel.get("renk", renk))
    return tb


def yuvarlak_kutu(slide, x, y, w, h, metin, dolgu="#FFFFFF", cizgi=MUREKKEP, boyut=11, kalin=False, renk=MUREKKEP,
                  sekil=MSO_SHAPE.ROUNDED_RECTANGLE, cizgi_kalinlik=1.0):
    s = slide.shapes.add_shape(sekil, Inches(x), Inches(y), Inches(w), Inches(h))
    if sekil == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.18
    s.shadow.inherit = False
    if dolgu is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(dolgu)
    if cizgi is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = rgb(cizgi)
        s.line.width = Pt(cizgi_kalinlik)
    tf = s.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for kenar in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, kenar, Inches(0.03))
    satirlar = metin if isinstance(metin, list) else [metin]
    for i, satir in enumerate(satirlar):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        parcalar = satir if isinstance(satir, list) else [(satir, {})]
        for parca, ozel in parcalar:
            r = p.add_run()
            r.text = parca
            r.font.size = Pt(ozel.get("boyut", boyut))
            r.font.bold = ozel.get("kalin", kalin)
            r.font.color.rgb = rgb(ozel.get("renk", renk))
    return s


def cizgi(slide, x1, y1, x2, y2, renk=MUREKKEP, kalinlik=0.75, kesik=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(renk)
    c.line.width = Pt(kalinlik)
    if kesik:
        c.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return c


def gecis_cubugu(slide, x, y, w, h, renk1, renk2):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.line.fill.background()
    s.shadow.inherit = False
    s.fill.gradient()
    s.fill.gradient_angle = 0
    st = s.fill.gradient_stops
    st[0].color.rgb = rgb(renk1)
    st[0].position = 0.0
    st[1].color.rgb = rgb(renk2)
    st[1].position = 1.0
    return s


def tablo(slide, x, y, genislikler, satir_yuk, basliklar, satirlar, boyut=9, baslik_dolgu=LACI,
          sutun_dolgu: dict[int, str] | None = None, kalin_son=False, hizalar=None, ilk_sutun_dolgu="#F4F6F9"):
    n_sat, n_sut = len(satirlar) + 1, len(basliklar)
    gf = slide.shapes.add_table(n_sat, n_sut, Inches(x), Inches(y), Inches(sum(genislikler)),
                                Inches(satir_yuk * n_sat))
    t = gf.table
    tblPr = t._tbl.tblPr
    stil = tblPr.find(qn("a:tableStyleId"))
    if stil is None:
        stil = etree.SubElement(tblPr, qn("a:tableStyleId"))
    stil.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # No Style, Table Grid -> kenarları biz çiziyoruz
    tblPr.set("firstRow", "0")
    tblPr.set("bandRow", "0")
    for j, g in enumerate(genislikler):
        t.columns[j].width = Inches(g)
    for i in range(n_sat):
        t.rows[i].height = Inches(satir_yuk)
    hizalar = hizalar or [PP_ALIGN.CENTER] * n_sut
    sutun_dolgu = sutun_dolgu or {}

    def yaz(i, j, metin, kalin, renk, dolgu):
        c = t.cell(i, j)
        c.fill.solid()
        c.fill.fore_color.rgb = rgb(dolgu)
        c.margin_left = c.margin_right = Inches(0.04)
        c.margin_top = c.margin_bottom = Inches(0.0)
        c.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = c.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = hizalar[j]
        r = p.add_run()
        r.text = metin
        r.font.size = Pt(boyut)
        r.font.bold = kalin
        r.font.color.rgb = rgb(renk)
        # yalnız alt kenar ince çizgi
        tcPr = c._tc.get_or_add_tcPr()
        for ad in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
            ln = etree.SubElement(tcPr, qn(ad), w="6350" if ad == "a:lnB" else "0")
            if ad == "a:lnB":
                sf = etree.SubElement(ln, qn("a:solidFill"))
                etree.SubElement(sf, qn("a:srgbClr"), val="D9DDE3")
            else:
                etree.SubElement(ln, qn("a:noFill"))
        # kenar öğeleri dolgudan önce gelmeli (şema sırası)
        dolgu_el = tcPr.find(qn("a:solidFill"))
        if dolgu_el is not None:
            tcPr.remove(dolgu_el)
            tcPr.append(dolgu_el)

    for j, b in enumerate(basliklar):
        yaz(0, j, b, True, "#FFFFFF", baslik_dolgu)
    for i, satir in enumerate(satirlar, start=1):
        son = kalin_son and i == n_sat - 1
        for j, v in enumerate(satir):
            dolgu = sutun_dolgu.get(j, ilk_sutun_dolgu if j == 0 else "#FFFFFF")
            yaz(i, j, v, son or (j == 0 and kalin_son), MUREKKEP, dolgu)
    return gf


def halka(slide, x, y, w, h, etiketler, degerler, renkler, delik=68):
    cd = CategoryChartData()
    cd.categories = etiketler
    cd.add_series("Kapasite", degerler)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_legend = False
    ch.has_title = False
    plot = ch.plots[0]
    for i, renk in enumerate(renkler):
        pt = plot.series[0].points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(renk)
        pt.format.line.color.rgb = rgb("#FFFFFF")
        pt.format.line.width = Pt(1.5)
    dn = ch._chartSpace.find(".//" + qn("c:doughnutChart"))
    hs = dn.find(qn("c:holeSize"))
    if hs is None:
        hs = etree.SubElement(dn, qn("c:holeSize"))
    hs.set("val", str(delik))
    fsa = dn.find(qn("c:firstSliceAng"))
    if fsa is not None:
        fsa.set("val", "0")
    return gf


# ------------------------------------------------------------------ veri

def veri() -> dict:
    o = data.epdk_onlisans()
    o = o[o["durum"] == "Yürürlükte"].copy()
    o["ad_key"] = o["il"].map(data.il_anahtari)
    tur = o.groupby("tesis_turu").agg(adet=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum"))
    il = o.pivot_table(index="ad_key", columns="tesis_turu", values="kurulu_mwe", aggfunc="sum", fill_value=0.0)
    il_ad = o.groupby("ad_key")["il"].first()
    il_adet = o.pivot_table(index="ad_key", columns="tesis_turu", values="kurulu_mwe", aggfunc="size", fill_value=0)
    firmalar = []
    for ad, desen in FIRMALAR:
        k = o[o["lisans_sahibi"].str.upper().str.contains(desen, regex=False)]
        g = k.groupby("tesis_turu")["kurulu_mwe"].sum()
        firmalar.append({"ad": ad, "ges": float(g.get("Güneş", 0.0)), "res": float(g.get("Rüzgar", 0.0)),
                         "toplam": float(k["kurulu_mwe"].sum()), "sahipler": sorted(k["lisans_sahibi"].unique())})
    en_buyuk = (o.groupby("lisans_sahibi")["kurulu_mwe"].sum().sort_values(ascending=False).head(8))
    takvim = (o.assign(yil=o["bitis"].dt.year)
              .pivot_table(index="yil", columns="tesis_turu", values="kurulu_mwe", aggfunc=["size", "sum"], fill_value=0))
    lis = data.epdk_lisans()
    isl = lis[(lis["durum"] == "Yürürlükte") & (lis["isletmedeki_depolama_mwh"] > 0)].copy()
    isl = isl.sort_values(["isletmedeki_depolama_mwh", "isletmedeki_depolama_mwe"], ascending=False).reset_index(drop=True)
    return {"o": o, "tur": tur, "il": il, "il_ad": il_ad, "il_adet": il_adet, "firmalar": firmalar,
            "en_buyuk": en_buyuk, "takvim": takvim, "isl": isl}


# ------------------------------------------------------------------ haritalar (PNG)

def _merkezler(geo: dict) -> dict[str, tuple[float, float]]:
    """İl çokgenlerinin en büyük parçasının kaba ağırlık merkezi (etiket konumu)."""
    sonuc = {}
    for f in geo["features"]:
        g = f["geometry"]
        cokgenler = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        dis = max((c[0] for c in cokgenler), key=len)
        xs, ys = zip(*dis)
        sonuc[f["properties"]["ad_key"]] = (sum(xs) / len(xs), sum(ys) / len(ys))
    return sonuc


def harita_png(renkler: dict[str, str], yol: Path, etiketler: list[tuple[str, str]] | None = None,
               genislik=1500, yukseklik=640) -> Path:
    geo = data.tr_il_geojson()
    anahtarlar = [f["properties"]["ad_key"] for f in geo["features"]]
    cs = [renkler.get(k, BOS_IL) for k in anahtarlar]
    n = len(cs)
    skala = [[i / (n - 1), c] for i, c in enumerate(cs)]
    fig = go.Figure(go.Choropleth(geojson=geo, featureidkey="properties.ad_key", locations=anahtarlar,
                                  z=list(range(n)), zmin=0, zmax=n - 1, colorscale=skala, showscale=False,
                                  marker_line_color="#FFFFFF", marker_line_width=0.9))
    if etiketler:
        m = _merkezler(geo)
        fig.add_trace(go.Scattergeo(
            lon=[m[k][0] for k, _ in etiketler], lat=[m[k][1] for k, _ in etiketler], mode="text",
            text=[t for _, t in etiketler], textfont=dict(size=22, color="#1B2A3A", family="Arial"),
            showlegend=False))
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)",
                    projection_type="mercator")
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", width=genislik, height=yukseklik)
    fig.write_image(str(yol), scale=2)
    _kirp(yol)
    return yol


def _kirp(yol: Path, pay: int = 8) -> None:
    """Haritanın etrafındaki boşluğu kırpar (saydam ya da beyaz kenarlar)."""
    from PIL import Image, ImageChops

    im = Image.open(yol).convert("RGBA")
    alfa = im.getchannel("A")
    kutu_ = alfa.getbbox() if alfa.getextrema()[0] < 255 else None
    if kutu_ is None or kutu_ == (0, 0, *im.size):
        bg = Image.new("RGB", im.size, (255, 255, 255))
        kutu_ = ImageChops.difference(im.convert("RGB"), bg).getbbox()
    if kutu_:
        x0, y0, x1, y1 = kutu_
        im = im.crop((max(0, x0 - pay), max(0, y0 - pay), min(im.width, x1 + pay), min(im.height, y1 + pay)))
    im.save(yol)


def baskin_renkler(il: pd.DataFrame) -> dict[str, str]:
    """Baskın teknoloji: RES payına göre sarı→yeşil geçiş; koyuluk toplam kapasiteye (log) göre."""
    top = il.sum(axis=1)
    lmax = math.log1p(top.max())
    sonuc = {}
    for k, t in top.items():
        if t <= 0:
            continue
        pay = float(il.loc[k].get("Rüzgar", 0.0)) / t
        taban = karistir(GES, RES, pay)
        yogun = 0.35 + 0.65 * (math.log1p(t) / lmax)
        sonuc[k] = karistir("#FFFFFF", taban, yogun)
    return sonuc


def sirali_renkler(seri: pd.Series, renk: str) -> dict[str, str]:
    seri = seri[seri > 0]
    lmax = math.log1p(seri.max())
    return {k: karistir("#FFFFFF", renk, 0.18 + 0.82 * (math.log1p(v) / lmax)) for k, v in seri.items()}


# ------------------------------------------------------------------ slaytlar

def sablonu_hazirla(sablon: Path) -> tuple[Presentation, dict]:
    prs = Presentation(str(sablon))
    sl = prs.slides
    # gerekecek görselleri al
    s7, s8, s9, s10 = (sl[i - 1] for i in SLAYTLAR)
    gr = {sh.name: sh for sh in s7.shapes}["Group 1"]
    alt = list(gr.shapes)
    logo_adlari = ["Picture 60", "Picture 61", "Picture 2", "Picture 64"]
    logolar = []
    for ad in logo_adlari:
        sh = next(x for x in alt if x.name == ad and x.shape_type == 13 and x.width > Inches(1))
        logolar.append(resim_blob(sh))
    kucuk = [x for x in alt if x.shape_type == 13 and x.width < Inches(1)]
    ikon_panel = resim_blob(min(kucuk, key=lambda x: x.width))
    ikon_turbin = resim_blob(max(kucuk, key=lambda x: x.width))
    s8_res = [x for x in s8.shapes if x.shape_type == 13]
    ikon_gunes = resim_blob(min(s8_res, key=lambda x: x.left))
    ikon_ruzgar = resim_blob(max(s8_res, key=lambda x: x.left))
    gazete = resim_blob(next(x for x in s9.shapes if x.shape_type == 13 and x.top > Inches(4.5)))
    gorseller = {"logolar": logolar, "panel": ikon_panel, "turbin": ikon_turbin, "gunes": ikon_gunes,
                 "ruzgar": ikon_ruzgar, "gazete": gazete}

    # yalnızca 7-10. slaytları bırak
    lst = prs.slides._sldIdLst
    for i, sld in reversed(list(enumerate(list(lst), start=1))):
        if i not in SLAYTLAR:
            prs.part.drop_rel(sld.rId)
            lst.remove(sld)
    return prs, gorseller


def temizle(slide, birak: tuple[str, ...]) -> dict:
    """Başlık, mesaj kutusu ve kaynak kutusu dışındaki tüm şekilleri siler; bırakılanları döndürür."""
    kalan = {}
    agac = slide.shapes._spTree
    for el in list(agac):  # python-pptx'in görmediği mc:AlternateContent (ör. Excel harita grafikleri)
        if el.tag.endswith("}AlternateContent"):
            ids = _r_idler(el)
            agac.remove(el)
            for r in ids:
                try:
                    slide.part.drop_rel(r)
                except KeyError:
                    pass
    for sh in list(slide.shapes):
        if sh.name in birak:
            kalan[sh.name] = sh
        else:
            sekil_sil(slide, sh)
    return kalan


def resim(slide, gorsel, x, y, w=None, h=None):
    blob, gw, gh = gorsel
    if w is not None and h is None:
        h = w * gh / gw
    elif h is not None and w is None:
        w = h * gw / gh
    return slide.shapes.add_picture(io.BytesIO(blob), Inches(x), Inches(y), Inches(w), Inches(h))


def kaynak_yaz(sh, tarih: str) -> None:
    metin_degistir(sh, f"Kaynak: EPDK ön lisans ve lisans listeleri ({tarih})")
    sh.width = Inches(5.5)


def slayt_1(slide, v, g, tmp: Path, tarih: str) -> None:
    k = temizle(slide, ("Title 2", "TextBox 43", "TextBox 39"))
    tur = v["tur"]
    ges, res = float(tur.loc["Güneş", "mwe"]), float(tur.loc["Rüzgar", "mwe"])
    adet = int(tur["adet"].sum())
    top = ges + res
    buyuk, kucuk = ("RES", "GES") if res > ges else ("GES", "RES")
    pay_b = max(ges, res) / top * 100
    metin_degistir(k["TextBox 43"],
                   f"Mevcut verilere göre {adet} adet ön lisans yürürlüktedir ({tr(top / 1000, 1)} GW). "
                   f"Depolamalı {buyuk}'ler {tr(max(ges, res) / 1000, 1)} GW (%{tr(pay_b)}) ile toplam ön lisans "
                   f"kapasitesi bakımından depolamalı {kucuk}'lerin ({tr(min(ges, res) / 1000, 1)} GW) üzerindedir.")
    kaynak_yaz(k["TextBox 39"], tarih)

    # sol: halka
    halka(slide, 0.35, 1.55, 3.1, 2.55, ["GES", "RES"], [ges, res], [GES, RES])
    kutu(slide, 1.15, 2.42, 1.5, 0.85, [[(f"{tr(top / 1000, 1)} GW", {"boyut": 18, "kalin": True})],
                                        [("Depolamalı santral", {"boyut": 8.5, "renk": GRI})],
                                        [("ön lisans kapasitesi", {"boyut": 8.5, "renk": GRI})]],
         hizala=PP_ALIGN.CENTER, dikey=MSO_ANCHOR.MIDDLE)
    n_ges, n_res = int(tur.loc["Güneş", "adet"]), int(tur.loc["Rüzgar", "adet"])
    yuvarlak_kutu(slide, 3.35, 1.95, 1.25, 0.62,
                  [[(f"{tr(ges / 1000, 1)} GW", {"boyut": 13, "kalin": True})], [(f"GES · {n_ges} proje", {"boyut": 8.5})]],
                  dolgu=GES_ACIK, cizgi=GES)
    yuvarlak_kutu(slide, 3.35, 2.75, 1.25, 0.62,
                  [[(f"{tr(res / 1000, 1)} GW", {"boyut": 13, "kalin": True})], [(f"RES · {n_res} proje", {"boyut": 8.5})]],
                  dolgu=RES_ACIK, cizgi=RES)

    # sağ: baskın teknoloji haritası
    il = v["il"]
    png = harita_png(baskin_renkler(il), tmp / "harita_baskin.png", genislik=1400, yukseklik=620)
    kutu(slide, 4.9, 1.5, 5.4, 0.25, "Ön lisansların illere dağılımı (baskın teknoloji)", boyut=10, kalin=True)
    slide.shapes.add_picture(str(png), Inches(4.85), Inches(1.78), Inches(5.55))
    gecis_cubugu(slide, 6.35, 4.27, 2.2, 0.1, GES, RES)
    kutu(slide, 5.0, 4.2, 1.3, 0.25, "GES ağırlıklı", boyut=8, hizala=PP_ALIGN.RIGHT, renk=GRI)
    kutu(slide, 8.62, 4.2, 1.3, 0.25, "RES ağırlıklı", boyut=8, renk=GRI)
    kutu(slide, 5.0, 4.42, 5.3, 0.22, "Renk tonu ildeki GES/RES payını, koyuluk toplam ön lisans kapasitesini gösterir; "
         "gri iller ön lisanssız.", boyut=7, renk=GRI, hizala=PP_ALIGN.CENTER, italik=True)

    # alt: firma kutuları
    cizgi(slide, 0.7, 4.75, 10.2, 4.75, renk="#BFC5CE", kalinlik=0.5)
    resim(slide, g["panel"], 0.78, 5.53, w=0.31)
    resim(slide, g["turbin"], 0.68, 5.98, w=0.5)
    xler = [1.35, 3.6, 5.85, 8.1]
    for i, (x, f, logo) in enumerate(zip(xler, v["firmalar"], g["logolar"])):
        blob, gw, gh = logo
        en, boy = (1.45, 1.45 * gh / gw)
        if boy > 0.62:
            boy, en = 0.62, 0.62 * gw / gh
        slide.shapes.add_picture(io.BytesIO(blob), Inches(x + (1.75 - en) / 2), Inches(4.85 + (0.62 - boy) / 2),
                                 Inches(en), Inches(boy))
        yildiz = "*" if f["ad"] == "Enerjisa" else ""
        ges_m = f"{tr(f['ges'])} MW" if f["ges"] > 0 else "–"
        yuvarlak_kutu(slide, x, 5.52, 1.75, 0.42, [[(ges_m + " ", {"kalin": True, "boyut": 10.5}),
                                                    (f"Depolamalı GES{yildiz}", {"boyut": 9})]],
                      dolgu=GES_ACIK, cizgi=GES)
        yuvarlak_kutu(slide, x, 6.0, 1.75, 0.42, [[(f"{tr(f['res'])} MW ", {"kalin": True, "boyut": 10.5}),
                                                   (f"Depolamalı RES{yildiz}", {"boyut": 9})]],
                      dolgu=RES_ACIK, cizgi=RES)
        kutu(slide, x, 6.46, 1.75, 0.3, f"Toplam {tr(f['toplam'])} MW", boyut=11, kalin=True, hizala=PP_ALIGN.CENTER)
        if i:
            cizgi(slide, x - 0.25, 4.95, x - 0.25, 6.7, renk="#D0D4DA", kalinlik=0.5)
    kutu(slide, 8.0, 6.8, 2.6, 0.32, "* Enerjisa'ya ait projeler Enerjisa Grubu dahilinde gösterilmektedir.",
         boyut=7, italik=True, renk=GRI)


def slayt_2(slide, v, g, tmp: Path, tarih: str) -> None:
    k = temizle(slide, ("Title 2", "TextBox 19", "TextBox 17"))
    il, il_ad, il_adet = v["il"], v["il_ad"], v["il_adet"]
    tur = v["tur"]
    ges_il = il["Güneş"].sort_values(ascending=False)
    res_il = il["Rüzgar"].sort_values(ascending=False)
    res_top = float(tur.loc["Rüzgar", "mwe"])
    ilk3_res = res_il.head(3)
    pay3 = ilk3_res.sum() / res_top * 100
    ges_ilk = ", ".join(il_ad[x] for x in ges_il.head(4).index)
    res_ilk = ", ".join(il_ad[x] for x in ilk3_res.index[:-1]) + " ve " + il_ad[ilk3_res.index[-1]]
    metin_degistir(k["TextBox 19"],
                   f"Depolamalı GES ön lisansları İç Anadolu ve güney illerinde ({ges_ilk}) yoğunlaşırken, "
                   f"depolamalı RES ön lisansları kuzeybatıda toplanmaktadır: {res_ilk} illeri, depolamalı RES "
                   f"kapasitesinin %{tr(pay3)}{ek_iyelik_belirtme(pay3)} oluşturur.")
    kaynak_yaz(k["TextBox 17"], tarih)

    for x0, ad, ikon, seri, renk, acik, kisa in (
            (0.45, "GES ve Enerji Depolama için Ön Lisanslar", g["gunes"], ges_il, GES, GES_ACIK, "Güneş"),
            (5.65, "RES ve Enerji Depolama için Ön Lisanslar", g["ruzgar"], res_il, RES, RES_ACIK, "Rüzgar")):
        resim(slide, ikon, x0, 1.95, w=0.42)
        kutu(slide, x0 + 0.5, 2.0, 4.3, 0.3, ad, boyut=11, kalin=True, hizala=PP_ALIGN.CENTER)
        cizgi(slide, x0 + 0.45, 2.33, x0 + 4.85, 2.33)
        ilk5 = seri[seri > 0].head(5)
        png = harita_png(sirali_renkler(seri, renk), tmp / f"harita_{kisa}.png",
                         genislik=1400, yukseklik=620)
        slide.shapes.add_picture(str(png), Inches(x0), Inches(2.42), Inches(4.85))
        n_il = int((seri > 0).sum())
        n_proje = int(il_adet[kisa].sum())
        toplam = float(seri.sum())
        kutu(slide, x0, 4.62, 4.85, 0.26,
             [[(f"{n_il} ilde {n_proje} proje, {tr(toplam / 1000, 1)} GW", {"kalin": True, "boyut": 9.5})]],
             hizala=PP_ALIGN.CENTER)
        satirlar = [[str(i), il_ad[k_], tr(v_), f"%{tr(v_ / toplam * 100)}"]
                    for i, (k_, v_) in enumerate(ilk5.items(), start=1)]
        tablo(slide, x0 + 0.55, 4.92, [0.35, 1.6, 0.95, 0.85], 0.235, ["", "İl", "MWe", "Pay"], satirlar,
              boyut=8.5, baslik_dolgu=renk, sutun_dolgu={2: acik, 3: acik},
              hizalar=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT])
    kutu(slide, 0.45, 6.38, 10.0, 0.25, "Koyu ton daha yüksek ön lisans kapasitesini gösterir; gri iller ön lisanssız. "
         "En yüksek kapasiteli 5 il tabloda verilmiştir.", boyut=7.5, italik=True, renk=GRI, hizala=PP_ALIGN.CENTER)


def slayt_3(slide, v, g, tmp: Path, tarih: str, rapor_yili: int) -> None:
    k = temizle(slide, ("Title 2", "TextBox 13", "TextBox 14"))
    tk = v["takvim"]
    yillar = list(range(rapor_yili, rapor_yili + 4))
    adet, mwe = tk["size"], tk["sum"]
    tur = v["tur"]
    ges_top, res_top = float(tur.loc["Güneş", "mwe"]), float(tur.loc["Rüzgar", "mwe"])
    pg = float(mwe.loc[rapor_yili, "Güneş"]) / ges_top * 100
    pr = float(mwe.loc[rapor_yili, "Rüzgar"]) / res_top * 100
    pg2 = float(mwe.loc[rapor_yili + 1, "Güneş"]) / ges_top * 100
    pr2 = float(mwe.loc[rapor_yili + 1, "Rüzgar"]) / res_top * 100
    metin_degistir(k["TextBox 13"],
                   f"Mevcut ön lisans takvimine göre, depolamalı GES kapasitesinin yaklaşık %{tr(pg)}{ek_iyelik_tamlayan(pg)}, "
                   f"depolamalı RES kapasitesinin ise yaklaşık %{tr(pr)}{ek_iyelik_tamlayan(pr)} ön lisans süresi "
                   f"{rapor_yili} yılı içerisinde sona erecektir. Asıl yoğunlaşma {rapor_yili + 1}’dedir: GES kapasitesinin "
                   f"%{tr(pg2)}{ek_iyelik(pg2)}, RES kapasitesinin %{tr(pr2)}{ek_iyelik(pr2)}.")
    kaynak_yaz(k["TextBox 14"], tarih)

    for x0, ad, ikon, kisa, renk, acik in ((0.9, "Depolamalı GES", g["gunes"], "Güneş", GES, GES_ACIK),
                                           (5.75, "Depolamalı RES", g["ruzgar"], "Rüzgar", RES, RES_ACIK)):
        resim(slide, ikon, x0, 1.85, w=0.55)
        kutu(slide, x0 + 0.65, 1.95, 3.0, 0.4, ad, boyut=15, kalin=True)
        satirlar, a_top, m_top = [], 0, 0.0
        for y in yillar:
            a = int(adet.loc[y, kisa]) if y in adet.index else 0
            m = float(mwe.loc[y, kisa]) if y in mwe.index else 0.0
            a_top += a
            m_top += m
            pay = m / (ges_top if kisa == "Güneş" else res_top) * 100
            satirlar.append([str(y), "-" if not a else str(a), "-" if not m else tr(m), "-" if not m else f"%{tr(pay, 1 if pay < 1 else 0)}"])
        satirlar.append(["TOPLAM", str(a_top), tr(m_top), "%100"])
        tablo(slide, x0, 2.5, [1.25, 0.95, 1.15, 0.8], 0.34, ["Ön lisans bitiş yılı", "Proje adedi", "Kapasite (MWe)", "Pay"],
              satirlar, boyut=9.5, sutun_dolgu={1: acik, 2: acik, 3: acik}, kalin_son=True)
        # yıllara göre pay çubuğu
        x = x0
        for y, satir in zip(yillar, satirlar):
            m = float(mwe.loc[y, kisa]) if y in mwe.index else 0.0
            w = 4.15 * m / m_top
            if w <= 0:
                continue
            ton = karistir("#FFFFFF", renk, 1.0 if y == rapor_yili else 0.35 + 0.15 * (y - rapor_yili))
            s = yuvarlak_kutu(slide, x, 4.66, w, 0.22, str(y) if w > 0.35 else "", dolgu=ton, cizgi="#FFFFFF",
                              sekil=MSO_SHAPE.RECTANGLE, boyut=7.5, renk="#FFFFFF" if y == rapor_yili else MUREKKEP,
                              cizgi_kalinlik=0.75)
            x += w

    # bilgi kutusu
    resim(slide, g["gazete"], 0.45, 5.2, w=0.67)
    s = yuvarlak_kutu(slide, 1.25, 5.12, 8.95, 1.05, "", dolgu=None, cizgi=MUREKKEP, sekil=MSO_SHAPE.RECTANGLE,
                      cizgi_kalinlik=0.75)
    s.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    kutu(slide, 1.35, 5.17, 8.75, 0.95,
         ["•  EPDK, ön lisans süresi içinde projelerinde gerekli ilerlemeyi göstermeyen şirketlerin süre uzatımı "
          "taleplerini reddederek söz konusu ön lisansları sonlandırmakta/iptal etmektedir.",
          "•  Mücbir sebep ya da izin süreçlerindeki aksamalar nedeniyle EPDK süre uzatımı yapabilmektedir."],
         boyut=10.5, kalin=True, dikey=MSO_ANCHOR.MIDDLE)


def slayt_4(slide, v, g, tmp: Path, tarih: str) -> None:
    k = temizle(slide, ("Title 2", "TextBox 19", "TextBox 14"))
    isl = v["isl"]
    n = len(isl)
    mwh, mwe = float(isl["isletmedeki_depolama_mwh"].sum()), float(isl["isletmedeki_depolama_mwe"].sum())
    gr = isl.groupby("tesis_turu").agg(n=("isletmedeki_depolama_mwh", "size"), mwh=("isletmedeki_depolama_mwh", "sum"),
                                       mwe=("isletmedeki_depolama_mwe", "sum"))
    ng, nr = int(gr.loc["Güneş", "n"]), int(gr.loc["Rüzgar", "n"])
    n_sirket = int(isl["lisans_sahibi"].nunique())
    from sunum.uret import ek_belirtme
    metin_degistir(k["TextBox 19"],
                   f"Türkiye’de işletmede bulunan {n} lisanslı elektrik depolama tesisinin toplam kapasitesi "
                   f"{tr(mwh, 1)} MWh, toplam kurulu gücü ise {tr(mwe, 1)} MWe’dir. Tesislerin {ng}{ek_belirtme(ng)} güneş, "
                   f"{nr}{ek_belirtme(nr)} rüzgâr enerjisiyle entegredir.")
    kaynak_yaz(k["TextBox 14"], tarih)

    # gösterge kartları
    kartlar = [("Toplam depolama kapasitesi", tr(mwh, 1), "MWh", LACI), ("Toplam depolama gücü", tr(mwe, 1), "MWe", "#1F6670"),
               ("Tesis / şirket", f"{n} / {n_sirket}", "", LACI), ("Ortalama süre", tr(mwh / mwe, 2), "saat", "#1F6670")]
    for i, (baslik, deger, birim, renk) in enumerate(kartlar):
        x = 0.55 + i * 2.45
        s = yuvarlak_kutu(slide, x, 1.6, 2.3, 0.66, "", dolgu="#FFFFFF", cizgi=renk, sekil=MSO_SHAPE.RECTANGLE,
                          cizgi_kalinlik=1.25)
        kutu(slide, x + 0.1, 1.63, 2.1, 0.22, baslik, boyut=8.5, renk=renk)
        kutu(slide, x + 0.1, 1.83, 2.1, 0.42, [[(deger, {"boyut": 20, "kalin": True, "renk": renk}),
                                                (f" {birim}" if birim else "", {"boyut": 10, "renk": renk})]])

    # tablo: ilk 10
    ilk = isl  # tüm işletmedeki tesisler
    satirlar = []
    for i, r in ilk.iterrows():
        satirlar.append([str(i + 1), kisa_sirket(r["lisans_sahibi"]), str(r["il"]),
                         "Rüzgâr" if r["tesis_turu"] == "Rüzgar" else "Güneş",
                         tr(r["isletmedeki_depolama_mwh"], 1), tr(r["isletmedeki_depolama_mwe"], 1)])
    gf = tablo(slide, 0.55, 2.42, [0.38, 3.45, 0.85, 0.7, 0.85, 0.85], 0.215,
               ["Sıra", "Lisans Sahibi", "İl", "Tür", "Kapasite (MWh)", "Güç (MWe)"], satirlar, boyut=8,
               hizalar=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT])
    t = gf.table
    for i, r in enumerate(ilk.itertuples(), start=1):
        renk = GES_ACIK if r.tesis_turu == "Güneş" else RES_ACIK
        c = t.cell(i, 3)
        c.fill.solid()
        c.fill.fore_color.rgb = rgb(renk)

    # sağ panel: teknoloji kırılımı
    x0 = 7.85
    kutu(slide, x0, 2.42, 2.5, 0.25, "Teknoloji kırılımı (MWh)", boyut=10, kalin=True)
    halka(slide, x0 - 0.05, 2.65, 2.55, 1.9, ["Güneş", "Rüzgâr"],
          [float(gr.loc["Güneş", "mwh"]), float(gr.loc["Rüzgar", "mwh"])], [GES, RES], delik=62)
    kutu(slide, x0 + 0.6, 3.33, 1.3, 0.55, [[(f"%{tr(gr.loc['Güneş', 'mwh'] / mwh * 100)}", {"boyut": 15, "kalin": True, "renk": GES})],
                                             [("güneş", {"boyut": 8, "renk": GRI})]],
         hizala=PP_ALIGN.CENTER, dikey=MSO_ANCHOR.MIDDLE)
    for j, (ad, ikon, kisa, renk, acik) in enumerate((("Güneş", g["gunes"], "Güneş", GES, GES_ACIK),
                                                     ("Rüzgâr", g["ruzgar"], "Rüzgar", RES, RES_ACIK))):
        y = 4.62 + j * 0.62
        yuvarlak_kutu(slide, x0, y, 2.5, 0.54, "", dolgu=acik, cizgi=renk)
        resim(slide, ikon, x0 + 0.07, y + 0.08, w=0.38)
        r = gr.loc[kisa]
        kutu(slide, x0 + 0.5, y + 0.03, 1.98, 0.5,
             [[(f"{ad}: {int(r['n'])} tesis", {"kalin": True, "boyut": 9.5})],
              [(f"{tr(r['mwh'], 1)} MWh · {tr(r['mwe'], 1)} MWe", {"boyut": 9})]], dikey=MSO_ANCHOR.MIDDLE)

    kutu(slide, 0.55, 2.42 + 0.215 * (len(ilk) + 1) + 0.08, 7.1, 0.75,
         [f"* Tablo, işletmedeki depolama kapasitesine (MWh) göre büyükten küçüğe sıralanmıştır; listedeki {n} "
          f"tesisin tümü gösterilmiştir.",
          "** Erguvan Enerji ve Soma Enerji, Polat Holding’in kontrolündedir. Oze Enerji, Gündüzkanat ailesi/grubu "
          "kontrolündedir. Artuklu GES Elektrik, Egesa mülkiyetindedir.",
          "Ortalama süre = toplam kapasite (MWh) / toplam güç (MWe)."],
         boyut=7.5, renk=GRI, italik=True)


def uret(cikti: Path, sablon: Path = VARSAYILAN_SABLON, tarih: str = "27.11.2026", rapor_yili: int = 2026,
         sadece: list[int] | None = None) -> Path:
    v = veri()
    prs, g = sablonu_hazirla(sablon)
    s1, s2, s3, s4 = prs.slides
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        slayt_1(s1, v, g, tmp, tarih)
        slayt_2(s2, v, g, tmp, tarih)
        slayt_3(s3, v, g, tmp, tarih, rapor_yili)
        slayt_4(s4, v, g, tmp, tarih)
        if sadece:  # yalnız istenen slaytlar (1-4)
            lst = prs.slides._sldIdLst
            for i, sld in reversed(list(enumerate(list(lst), start=1))):
                if i not in sadece:
                    prs.part.drop_rel(sld.rId)
                    lst.remove(sld)
        cikti.parent.mkdir(parents=True, exist_ok=True)
        prs.save(str(cikti))
    return cikti


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", type=Path, default=KOK / "cikti" / "Depolama_Piyasasi_2026-11.pptx")
    ap.add_argument("--tarih", default="27.11.2026", help="EPDK listesinin tarihi (kaynak satırında)")
    ap.add_argument("--rapor-yili", type=int, default=2026)
    ap.add_argument("--slaytlar", type=int, nargs="*", help="yalnız bu slaytlar (1-4), ör. --slaytlar 4")
    a = ap.parse_args()
    print("Yazıldı:", uret(a.cikti, tarih=a.tarih, rapor_yili=a.rapor_yili, sadece=a.slaytlar))


if __name__ == "__main__":
    main()
