"""İki bölüm: "Güncel Gelişmeler ve Beklentiler" ve "Lisanssız Elektrik Üretimi" (Aralık 2026 itibarıyla).

Bölüm kapakları ana şablonun bölüm kapağından (slayt 11), içerik slaytları başlık biçiminden (slayt 12) kopyalanır;
içerik baştan, infografik öğelerle çizilir. Kaynaklar: ETKB (Milli Enerji 2040, COP31 açıklamaları), EPDK kararları,
Resmî Gazete, AYM, TBMM kanun teklifi 2/4042, TEİAŞ, Ember ve basın açıklamaları (slayt altlarında).

Kullanım:
    PYTHONPATH=. python sunum/gelismeler_lisanssiz_slaytlari.py [--cikti sunum/cikti/Gelismeler_ve_Lisanssiz_2026-12.pptx]
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from config import DATA_DIR
from sunum.depolama_slaytlari import GRI, MUREKKEP, cizgi, kutu, metin_degistir, rgb, tablo, temizle, yuvarlak_kutu
from sunum.milli_enerji_2040_slaytlari import (ACIK, LACI, SARI, alt_baslik, cubuk, kartlar, kaynak, maddeler,
                                               not_kutusu)
from sunum.uret import VARSAYILAN_SABLON, tr

KOK = Path(__file__).resolve().parent
GES, RES, HES, YESIL, MOR, TURUNCU, KIRMIZI = "#E8B317", "#2E8B57", "#2F6FB0", "#1E7B5A", "#6A4C93", "#E07B00", "#C0392B"
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


# ------------------------------------------------------------------ slayt kopyalama ve ortak öğeler

def kopyala(prs, kaynak_slayt):
    """Slaytı (görselleri dahil) sona kopyalar."""
    yeni = prs.slides.add_slide(kaynak_slayt.slide_layout)
    for sh in list(yeni.shapes):
        sh._element.getparent().remove(sh._element)
    harita: dict[str, str] = {}
    for el in kaynak_slayt.shapes._spTree.iterchildren():
        if el.tag.endswith("}nvGrpSpPr") or el.tag.endswith("}grpSpPr"):
            continue
        y = copy.deepcopy(el)
        for e in y.iter():
            for k, v in list(e.attrib.items()):
                if k.startswith(R_NS):
                    if v not in harita:
                        rel = kaynak_slayt.part.rels[v]
                        harita[v] = (yeni.part.relate_to(rel.target_ref, rel.reltype, is_external=True) if rel.is_external
                                     else yeni.part.relate_to(rel._target, rel.reltype))
                    e.set(k, harita[v])
        yeni.shapes._spTree.append(y)
    return yeni


def baslik(slide, on: str, alt: str) -> None:
    sh = next(s for s in slide.shapes if s.name == "Title 2")
    p = sh.text_frame.paragraphs[0]
    for r in p.runs[1:-1]:
        r._r.getparent().remove(r._r)
    p.runs[0].text = f"{on} –"
    p.runs[-1].text = f" {alt}"


def mesaj(slide, metin: str) -> None:
    sh = next(s for s in slide.shapes if s.name == "TextBox 3")
    metin_degistir(sh, metin)


def daire(slide, x, y, d, metin, renk, boyut=12, yazi="#FFFFFF"):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(renk)
    s.line.fill.background()
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = metin
    r.font.size = Pt(boyut)
    r.font.bold = True
    r.font.color.rgb = rgb(yazi)
    return s


def kart(slide, x, y, w, h, baslik_, govde, renk=LACI, boyut=9.5, rozet: str | None = None, govde_kalin_ilk=False):
    """Üstte renkli başlık şeridi, altında açık zemin ve maddeler bulunan kart."""
    yuvarlak_kutu(slide, x, y, w, h, "", dolgu="#FFFFFF", cizgi="#D5DAE1", cizgi_kalinlik=0.75)
    bas = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(0.34))
    bas.fill.solid()
    bas.fill.fore_color.rgb = rgb(renk)
    bas.line.fill.background()
    bas.shadow.inherit = False
    x_metin = x + 0.1
    if rozet:
        daire(slide, x + 0.06, y + 0.04, 0.26, rozet, "#FFFFFF", boyut=9, yazi=renk)
        x_metin = x + 0.38
    kutu(slide, x_metin, y + 0.02, w - (x_metin - x) - 0.05, 0.3, baslik_, boyut=10, kalin=True, renk="#FFFFFF",
         dikey=MSO_ANCHOR.MIDDLE)
    if isinstance(govde, str):
        govde = [govde]
    icerik = []
    for i, g in enumerate(govde):
        if isinstance(g, tuple):
            icerik.append([(g[0] + " ", {"kalin": True}), (g[1], {})])
        else:
            icerik.append([(g, {"kalin": govde_kalin_ilk and i == 0})])
    tb = kutu(slide, x + 0.1, y + 0.4, w - 0.2, h - 0.45, icerik, boyut=boyut)
    for p in tb.text_frame.paragraphs:
        p.space_after = Pt(3)


def buyuk_sayi(slide, x, y, w, sayi, etiket, renk=LACI, boyut=24):
    kutu(slide, x, y, w, 0.45, [[(sayi, {"boyut": boyut, "kalin": True, "renk": renk})]], hizala=PP_ALIGN.CENTER)
    kutu(slide, x, y + 0.45, w, 0.4, etiket, boyut=8.5, renk=GRI, hizala=PP_ALIGN.CENTER)


def zaman_cizgisi(slide, y, olaylar: list[tuple[str, str, str, str]], x0=0.45, x1=10.4, kutu_h=1.25, kutu_w=None, boyut=9):
    """olay: (tarih, başlık, metin, renk). Kutular sırayla çizginin üstüne/altına yerleşir."""
    cizgi(slide, x0, y, x1, y, renk=MUREKKEP, kalinlik=2)
    n = len(olaylar)
    adim = (x1 - x0) / n
    kutu_w = kutu_w or adim * 1.55
    for i, (tarih, bas, metin, renk) in enumerate(olaylar):
        xc = x0 + adim * (i + 0.5)
        daire(slide, xc - 0.11, y - 0.11, 0.22, "", renk)
        ust = i % 2 == 0
        kx = min(max(xc - kutu_w / 2, x0), x1 - kutu_w)
        ky = y - 0.25 - kutu_h if ust else y + 0.25
        cizgi(slide, xc, y - 0.11 if ust else y + 0.11, xc, ky + kutu_h if ust else ky, renk=renk, kalinlik=1)
        yuvarlak_kutu(slide, kx, ky, kutu_w, kutu_h, "", dolgu="#F7F8FA", cizgi=renk, cizgi_kalinlik=1)
        kutu(slide, kx + 0.08, ky + 0.04, kutu_w - 0.16, kutu_h - 0.08,
             [[(tarih, {"kalin": True, "renk": renk, "boyut": boyut + 1})], [(bas, {"kalin": True, "boyut": boyut})],
              [(metin, {"boyut": boyut - 0.5})]], boyut=boyut)


# ------------------------------------------------------------------ BÖLÜM A: Güncel Gelişmeler ve Beklentiler

A_ON = "Güncel Gelişmeler"


def a_1(s) -> None:
    baslik(s, A_ON, "Milli Enerji 2040 ve COP31")
    mesaj(s, "5 Kasım 2026’da açıklanan Milli Enerji 2040, 500 milyar dolarlık yatırımla kurulu gücü 281 GW’a, elektrik talebini 680 TWh’e taşımayı hedefliyor; Antalya’daki COP31’de elektrifikasyon, enterkonneksiyon ve nükleer öne çıktı.")
    kartlar(s, 1.72, [("500 mlr $", "Toplam yatırım (2025–2040)"), ("281 GW", "Kurulu güç hedefi (bugün 123 GW)"),
                      ("680 TWh", "Elektrik talebi (bugün 365 TWh)"), ("%36", "Elektrikleşme oranı hedefi")])
    alt_baslik(s, 0.45, 2.72, 4.8, "Milli Enerji 2040: hedef mimarisi")
    satir = [["Güneş / rüzgâr", "26 / 15 GW", "112 / 63 GW"], ["Nükleer", "–", "10 GW"],
             ["Yenilenebilir payı", "%63", "%77"], ["Batarya depolama", "~0,5 GWh", "140 GWh"],
             ["Enterkonneksiyon", "5,4 GW", "15 GW"], ["Elektrikli + hibrit araç", "~0,5 mn", "20 mn"]]
    tablo(s, 0.45, 3.15, [2.0, 1.4, 1.4], 0.32, ["Gösterge", "2025", "2040"], satir, boyut=8.5, baslik_dolgu=LACI,
          sutun_dolgu={2: "#FFF4CC"}, hizalar=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER])
    alt_baslik(s, 5.6, 2.72, 4.8, "COP31 Antalya (Kasım 2026): öne çıkanlar")
    maddeler(s, 5.6, 3.15, 4.8, 2.4, [
        ("Elektrifikasyon:", "Türkiye, eylem gündeminde küresel ölçekte 2035’e kadar %35 elektrifikasyon hedefini öne çıkardı."),
        ("Enterkonneksiyon:", "Komşu ülkelerle bağlantı kapasitesinin 5,4 GW’tan 15 GW’a, yaklaşık 3 katına çıkarılması."),
        ("Nükleer:", "Bakan Bayraktar iklim hedefleri için nükleerin şart olduğunu vurguladı; zirvede Kanada’nın AtkinsRéalis "
                     "şirketiyle 4,5 GW’lık CANDU santrali için fizibilite anlaşması imzalandı."),
        ("Yenilenebilir:", "Kurulu güçte yenilenebilir payının %63’ten %77’ye çıkarılması ve yatırım çağrısı."),
    ], boyut=9)
    not_kutusu(s, 0.45, 5.75, 9.95, 0.75,
               [[("Bakan Bayraktar: ", {"kalin": True}),
                 ("Petrol ve doğal gaz ihtiyacının yurt içi ve yurt dışı milli üretimle karşılanma oranının %15’ten %100’e, "
                  "dışa bağımlılığın 2030’larda %50’nin altına indirilmesi hedefleniyor.", {})]], boyut=9.5)
    kaynak(s, "ETKB, Milli Enerji 2040 lansmanı (5 Kasım 2026); AA ve basın, COP31 Antalya açıklamaları (Kasım 2026).")


def a_2(s) -> None:
    baslik(s, A_ON, "Yenilenebilir Kapasite Tahsisleri")
    mesaj(s, "YEKA 2026’da 18 sahada 2.285 MW tahsis edildi (yaklaşık 1,9 milyar dolar yatırım). ACWA Power’ın 2 GW’lık GES anlaşmaları yürürlüğe girdi; ilk deniz üstü rüzgâr YEKA’sı 2027’nin ilk çeyreğine kaldı.")
    kartlar(s, 1.72, [("2.285 MW", "YEKA 2026: 18 yarışma"), ("1,9 mlr $", "Öngörülen yatırım"),
                      ("2 GW", "ACWA Power GES (Sivas + Karaman)"), ("1 GW", "İlk deniz üstü rüzgâr YEKA’sı")])
    alt_baslik(s, 0.45, 2.72, 3.2, "YEKA 2026 tahsisleri (MW)")
    cubuk(s, 0.35, 3.15, 3.3, 2.0, ["YEKA RES-2026", "YEKA GES-2026"], [("MW", [1500, 785], LACI)], gap=45, eksen_max=1900)
    kutu(s, 0.45, 5.15, 3.2, 0.5, "RES: Sivas, Balıkesir, Manisa, Kütahya’da 7 saha. GES: 11 saha, taban 3,25 €c/kWh, "
                                  "37,9 mn € katkı bedeli.", boyut=7.5, italik=True, renk=GRI)
    kart(s, 3.85, 2.72, 3.15, 2.95, "ACWA Power: 5 GW çerçeve", [
        ("1. aşama 2 GW:", "Sivas 1 GW (2,35 €c/kWh) ve Karaman Taşeli 1 GW (1,99 €c/kWh); anlaşmalar yürürlüğe girdi."),
        ("Finansman:", "Uluslararası kalkınma ve ticari bankalardan destek; ilk kullandırım 2028."),
        ("2. aşama 3 GW:", "Çalışmalar ileri aşamada; bir bölümünde depolama hedefleniyor."),
    ], renk=TURUNCU, rozet="1")
    kart(s, 7.2, 2.72, 3.2, 2.95, "Deniz üstü rüzgâr", [
        ("Aday sahalar:", "Saros Körfezi, Gökçeada, Bozcaada ve Edremit açıkları."),
        ("YEKA DÜRES-2026:", "1.000 MW bağlantı kapasitesi, 49 yıllık kullanım hakkı; şartname taslağı yayımlandı."),
        ("Takvim:", "İhale 2027’nin ilk çeyreğine kaydı (ilk hedef 2026). Hedef 2035’te 5 GW."),
    ], renk=HES, rozet="2")
    not_kutusu(s, 0.45, 5.85, 9.95, 0.65,
               [[("Beklenti: ", {"kalin": True}),
                 ("YEKA’nın kanuni çerçevesi AYM kararı sonrası yeniden düzenleniyor (bkz. mevzuat gündemi); 2027 ihale takvimi "
                  "kanun teklifinin yasalaşmasına bağlı.", {})]], boyut=9.5)
    kaynak(s, "ETKB; AA (3 Kasım 2026, YEKA 2026 sonuçları); ACWA Power ve ETKB açıklamaları; YEKA DÜRES-2026 şartname taslağı.")


def a_3(s) -> None:
    baslik(s, A_ON, "Depolama ve Esneklik")
    mesaj(s, "Depolamalı ön lisanslarda yaklaşık 29 GWh’lik proje stoku var, ancak işletmedeki lisanslı depolama 0,55 GWh. 2040’taki 140 GWh hedefi için ön lisansların yatırıma dönüşmesi ve DEKA modeli belirleyici olacak.")
    kartlar(s, 1.72, [("0,55 GWh", "İşletmedeki lisanslı depolama (14 tesis)"), ("~29 GWh", "Depolamalı ön lisanslar"),
                      ("140 GWh", "2040 batarya hedefi"), ("6 GW", "2040 pompaj depolamalı HES")])
    alt_baslik(s, 0.45, 2.72, 5.0, "Depolama kapasitesi: mevcut, boru hattı ve hedef (GWh)")
    cubuk(s, 0.35, 3.15, 5.1, 2.45, ["İşletmede (lisanslı)", "Lisanslarda", "Ön lisanslarda", "2040 hedefi"],
          [("GWh", [0.55, 8.2, 28.9, 140.0], LACI)], bicim="#,##0.0", gap=40, eksen_max=170)
    alt_baslik(s, 5.75, 2.72, 4.65, "Gündemdeki başlıklar")
    maddeler(s, 5.75, 3.15, 4.65, 2.5, [
        ("DEKA:", "YEKA benzeri Depolama Kaynak Alanı modeli açıklandı; Aralık 2026 itibarıyla ihale duyurusu yapılmadı."),
        ("2026 devreye alma:", "Sektör beklentisi 1,5–2 GW; Şubat 2026’da 208 MW depolamalı RES/GES işletmedeydi (Ember)."),
        ("İlk müstakil tesis:", "Aksa’nın Şanlıurfa’daki 50 MW RASA tesisi, tedarik lisansı kapsamında ilk müstakil depolama."),
        ("Lisanssız:", "2 Nisan 2026 yönetmeliğiyle lisanssız tesislere elektriksel güce kadar depolama imkânı."),
    ], boyut=9)
    not_kutusu(s, 0.45, 5.85, 9.95, 0.65,
               [[("Beklenti: ", {"kalin": True}),
                 ("Depolamalı ön lisansların %15–17’sinin süresi 2026 sonunda doluyor; EPDK’nın süre uzatma/iptal kararları ve "
                  "yan hizmet piyasası tasarımı yatırım hızını belirleyecek.", {})]], boyut=9.5)
    kaynak(s, "EPDK lisans ve ön lisans listeleri (27.11.2026); ETKB Milli Enerji 2040; Ember, Türkiye Elektrik Görünümü 2026; "
              "EDEDER; şirket açıklamaları.")


def a_4(s) -> None:
    baslik(s, A_ON, "Hibrit Tahsis ve Yüzer GES")
    mesaj(s, "EPDK’nın 16 Nisan 2026 tarihli 14482 sayılı kararıyla mevcut yenilenebilir santrallerin hibrite dönüşümü için 1.500 MW tahsis edildi; bunun %87’si HES’lere ayrıldı. Yüzer GES’te ~3.000 MW hedefi korunuyor.")
    kartlar(s, 1.72, [("1.500 MW", "Hibrit tahsis toplamı"), ("1.300 MW", "HES (%87)"), ("100 + 100 MW", "Biyokütle + jeotermal"),
                      ("~3.000 MW", "Yüzer GES hedefi")])
    alt_baslik(s, 0.45, 2.72, 3.3, "Kaynak türüne göre tahsis")
    cd = CategoryChartData(number_format="#,##0")
    cd.categories = ["HES", "Biyokütle", "Jeotermal"]
    cd.add_series("MW", [1300, 100, 100])
    gf = s.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(0.45), Inches(3.1), Inches(3.2), Inches(2.6), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(8)
    for i, renk in enumerate((HES, "#2E8B57", TURUNCU)):
        pt = ch.plots[0].series[0].points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(renk)
    dl = ch.plots[0].series[0].data_labels
    dl.show_value = True
    dl.font.size = Pt(8)
    dl.font.bold = True
    alt_baslik(s, 3.95, 2.72, 6.45, "Tahsis kuralları")
    kart(s, 3.95, 3.15, 3.15, 2.45, "Hidroelektrik (HES)", [
        ("≤ 5 MWe:", "tahsis = işletmedeki kurulu güç."),
        ("> 5 MWe:", "5 MW + 5 MWe’yi aşan kurulu gücün %25’i."),
        ("Azami:", "santral başına 20 MW."),
        ("Öncelik:", "son 5 yılda kapasite faktörü en düşük HES’ler; YEKDEM şartı yok."),
    ], renk=HES)
    kart(s, 7.25, 3.15, 3.15, 2.45, "Biyokütle ve jeotermal", [
        ("≤ 3 MWe:", "tahsis = işletmedeki kurulu güç."),
        ("> 3 MWe:", "3 MW + 3 MWe’yi aşan kurulu gücün %25’i."),
        ("Azami:", "santral başına 10 MW."),
        ("Şart:", "YEKDEM süresini tamamlamış olmak."),
    ], renk=YESIL)
    not_kutusu(s, 0.45, 5.85, 9.95, 0.65,
               [[("Yüzer GES: ", {"kalin": True}),
                 ("Özel sektör veya EÜAŞ eliyle yaklaşık 3.000 MW kapasite hedefleniyor; Aralık 2026 itibarıyla somut ihale "
                  "duyurusu bulunmuyor. Baraj göllerinde mevcut iletim altyapısından yararlanılması avantaj.", {})]], boyut=9.5)
    kaynak(s, "EPDK, 16.04.2026 tarihli ve 14482 sayılı Kurul Kararı; ETKB, Enerjide 2026 Vizyonu.")


def a_5(s) -> None:
    baslik(s, A_ON, "Nükleer ve Doğal Gaz")
    mesaj(s, "Akkuyu’nun ilk ünitesinde ilk elektrik için son testler sürüyor; Sinop için Güney Kore, CANDU için Kanada ile anlaşmalar imzalandı. ENKA’nın 852 MW’lık santrali 10 yıl aradan sonra devreye giren ilk KÇS oldu.")
    kartlar(s, 1.72, [("4.800 MW", "Akkuyu (4 × 1.200 MW)"), ("10 GW", "2040 nükleer hedefi"),
                      ("852 MW", "ENKA Kırklareli KÇS (Mayıs 2026)"), ("+10 GW", "2035’e kadar yeni gaz kapasitesi hedefi")])
    alt_baslik(s, 0.45, 2.72, 9.95, "Nükleer takvim")
    zaman_cizgisi(s, 4.4, [
        ("Haziran 2026", "Akkuyu 1. ünite", "Temsili yakıt yükleme provası tamamlandı.", HES),
        ("2026 sonu", "İlk elektrik hedefi", "Bakanlık hedefi yıl sonu; yakıt yükleme takvimine göre 2027 başına kayabilir.", KIRMIZI),
        ("3 Kasım 2026", "Sinop", "Güney Kore ile finansman işbirliği mutabakatı.", LACI),
        ("12 Kasım 2026", "CANDU, 4,5 GW", "AtkinsRéalis ile 6 üniteli santral için fizibilite (COP31).", TURUNCU),
        ("2027", "Karar yılı", "Sinop ve Trakya için belirleyici yıl; SMR’ler değerlendiriliyor.", YESIL),
    ], kutu_h=0.9, boyut=8)
    not_kutusu(s, 0.45, 5.65, 9.95, 0.85,
               [[("Doğal gaz: ", {"kalin": True}),
                 ("ENKA–GE Vernova Kırklareli santrali %63’ün üzerinde verimle çalışan ilk HA teknolojili santral. Doğal gaz kurulu "
                  "gücün yaklaşık beşte birini, 2025 üretiminin %23’ünü oluşturuyor; esneklik ihtiyacı için 2035’e kadar ilave "
                  "10 GW gaz kapasitesi hedefleniyor.", {})]], boyut=9.5)
    kaynak(s, "ETKB; Akkuyu Nükleer A.Ş.; AA; Evrensel (3 Kasım 2026); Gazete Oksijen (12 Kasım 2026); ENKA ve GE Vernova "
              "açıklamaları (Mayıs 2026).")


def a_6(s) -> None:
    baslik(s, A_ON, "Mevzuat Gündemi: AYM Kararı ve Yeni Kanun Teklifi")
    mesaj(s, "AYM’nin YEKA yarışma usulüne ve lisanssızda lisans alma bedeline ilişkin iptali 10 Aralık 2026’da yürürlüğe giriyor. Boşluğu doldurmak için 12 Kasım’da sunulan kanun teklifi komisyonda kabul edildi.")
    kart(s, 0.45, 1.72, 4.85, 2.4, "AYM kararı (E.2024/133, K.2025/233)", [
        ("Karar / RG:", "26 Kasım 2025 / 10 Mart 2026."),
        ("İptal:", "YEKA yarışma usul ve esaslarının Bakanlıkça şartnamede belirlenmesi; lisanssızdan lisanslıya geçişte "
                   "“lisans alma bedeli”."),
        ("Gerekçe:", "bedelin miktarı ve sınırlarının kanunda gösterilmemesi."),
        ("Yürürlük:", "9 ay ertelendi; 10 Aralık 2026."),
        ("Etkilenmeyen:", "imzalanmış YEKA sözleşmeleri ve işletmedeki santraller."),
    ], renk=KIRMIZI, rozet="§")
    kart(s, 5.55, 1.72, 4.85, 2.4, "Kanun teklifi 2/4042 (12 Kasım 2026)", [
        ("YEKA:", "kapalı teklif, açık eksiltme ve açık artırma yöntemleri kanuna yazılıyor."),
        ("Lisanssız → lisanslı:", "10 yılını dolduran ve en az 750 kW olan tesisler talep halinde geçebilir."),
        ("Lisans bedeli:", "MW başına, EPDK birim yatırım tutarının %30’unu aşamaz; YEKDEM’e katkı."),
        ("Kapasite artışı:", "RES/GES’te MW başına bedel birim yatırımın %50’sini aşamaz (TEİAŞ)."),
        ("Durum:", "komisyonda kabul (19 Kasım); Genel Kurul görüşmesi bekleniyor."),
    ], renk=LACI, rozet="+")
    zaman_cizgisi(s, 5.35, [
        ("10 Mart 2026", "AYM kararı RG’de", "9 aylık erteleme başladı.", KIRMIZI),
        ("13 Haziran 2026", "CBK 11415", "10 yılı dolan lisanssızlar için fiyat: min(PTF; 0,9 × YEKDEM).", TURUNCU),
        ("12–19 Kasım 2026", "Kanun teklifi", "TBMM’ye sunuldu, komisyonda kabul edildi.", LACI),
        ("10 Aralık 2026", "İptal yürürlükte", "Kanun yetişmezse yeni YEKA ve lisans geçişi için hukuki boşluk.", KIRMIZI),
    ], kutu_h=0.75, boyut=8, kutu_w=2.6)
    kaynak(s, "AYM, E.2024/133, K.2025/233 (RG 10.03.2026); TBMM, 2/4042 esas sayılı kanun teklifi; CBK 11415 (RG 13.06.2026); "
              "Yeşil Haber, GENSED.")


# ------------------------------------------------------------------ BÖLÜM B: Lisanssız Elektrik Üretimi

B_ON = "Lisanssız Elektrik Üretimi"


def b_1(s) -> None:
    baslik(s, B_ON, "Türkiye’de Lisanssız Santrallerin Gelişimi")
    d = pd.read_csv(Path(DATA_DIR) / "lisanssiz_kurulu_guc.csv", encoding="utf-8-sig")
    yillik = d[d["donem"].astype(str).str.fullmatch(r"\d{4}")]
    son = d[d["donem"].astype(str).str.contains("güncel")].iloc[-1]
    kat = list(yillik["donem"].astype(str)) + ["2026/11"]
    deg = list(yillik["kurulu_guc_gw"].astype(float)) + [float(son["kurulu_guc_gw"])]
    mesaj(s, f"Lisanssız kurulu güç 2016’daki {tr(deg[0], 1)} GW’tan Kasım 2026’da yaklaşık {tr(deg[-1], 1)} GW’a yükseldi. "
             f"Kapasitenin yaklaşık %97’si GES; sanayicilerin elinde 23,5 GW öz tüketim amaçlı kapasite bulunuyor.")
    alt_baslik(s, 0.45, 1.72, 6.2, "Lisanssız kurulu güç gelişimi (GW)")
    ch = cubuk(s, 0.35, 2.1, 6.4, 2.85, kat, [("GW", deg, HES)], tur=XL_CHART_TYPE.COLUMN_CLUSTERED, bicim="#,##0.0",
               gap=35, eksen_max=31)
    son_nokta = ch.plots[0].series[0].points[len(deg) - 1]
    son_nokta.format.fill.solid()
    son_nokta.format.fill.fore_color.rgb = rgb(GES)
    buyuk_sayi(s, 6.95, 1.85, 3.45, f"{tr(deg[-1], 1)} GW", "Lisanssız kurulu güç (Kasım 2026)", renk=HES)
    buyuk_sayi(s, 6.95, 2.85, 3.45, "%97", "Güneşin lisanssız kapasitedeki payı", renk=GES)
    buyuk_sayi(s, 6.95, 3.85, 3.45, f"x{tr(deg[-1] / deg[0], 0)}", "2016’ya göre büyüme", renk=LACI)
    alt_baslik(s, 0.45, 5.05, 9.95, "Büyümenin sürükleyicileri")
    surukleyici = [("Maliyet", "Panel ve ekipman maliyetleri geriledi"), ("Enerji güvenliği", "Yüksek enerji fiyatları yatırımı özendirdi"),
                   ("Mahsuplaşma", "Öz tüketimle mahsup fizibiliteyi güçlendirdi"), ("Güneş potansiyeli", "Yüksek ışınım ve güneşlenme"),
                   ("Hızlı kurulum", "Çatı ve arazi GES’i kısa sürede devreye"), ("ESG baskısı", "Karbon hedefleri ve yeşil finansman")]
    w = 9.95 / 6
    for i, (b, m) in enumerate(surukleyici):
        x = 0.45 + i * w
        daire(s, x + w / 2 - 0.17, 5.5, 0.34, str(i + 1), [LACI, HES, YESIL, GES, TURUNCU, MOR][i], boyut=10)
        kutu(s, x + 0.03, 5.88, w - 0.06, 0.65, [[(b, {"kalin": True, "boyut": 8.5})], [(m, {"boyut": 7.5, "renk": GRI})]],
             hizala=PP_ALIGN.CENTER)
    kaynak(s, "TEİAŞ (YTBS, 25.11.2026); EPDK; ETKB.", "2016–2025 yıl sonu değerleri; 2026/11 TEİAŞ YTBS güncel değeri.")


def b_2(s) -> None:
    baslik(s, B_ON, "Mevzuatın Gelişimi (2010–2026)")
    mesaj(s, "2010’da öz tüketim amacıyla başlayan lisanssız üretim, kapasite sınırlarının netleşmesiyle olgunlaştı; 2026’da saatlik mahsuplaşma, depolama ve satış limitleriyle disiplinli bir öz tüketim modeline dönüştü.")
    zaman_cizgisi(s, 3.05, [
        ("2010", "İlk yönetmelik", "500 kW’a kadar, tüketimden bağımsız kurulum.", LACI),
        ("2013", "1 MW üst sınırı", "6446 sayılı Kanun ile 500 kW → 1 MW.", HES),
        ("2016", "Dağıtım bedeli", "2018 öncesi tesislere %75 indirim; 2022’de kaldırıldı.", MOR),
        ("2019", "5 MW ve yeni fiyat", "Alım fiyatı abone grubunun tek zamanlı tarifesi.", YESIL),
    ], kutu_h=0.85, boyut=8.5)
    zaman_cizgisi(s, 5.4, [
        ("2020", "10 yıl sonrası", "Lisans (PTF’nin %15’i katkı) ya da CK fiyatından satış.", LACI),
        ("Mart 2022", "Sözleşme gücü", "Belediye, sanayi, tarımsal sulama için sözleşme gücünün 2 katı.", HES),
        ("Nisan–Mayıs 2026", "Mahsuplaşma reformu", "Saatlik mahsup, depolama, 2 kat satış limiti.", KIRMIZI),
        ("Haziran 2026", "CBK 11415", "10 yılı dolanlar: min(PTF; 0,9 × YEKDEM).", TURUNCU),
    ], kutu_h=0.85, boyut=8.5)
    kaynak(s, "EPDK; Elektrik Piyasasında Lisanssız Elektrik Üretim Yönetmeliği; Resmî Gazete.")


def b_3(s) -> None:
    baslik(s, B_ON, "2 Nisan 2026 Yönetmelik Değişiklikleri")
    mesaj(s, "2 Nisan 2026 değişikliğiyle mahsuplaşma, depolama, güç ve üretim sınırları, kabul öncesi yaptırımlar ve ekipman üretim tarihine yeni esaslar getirildi; saatlik mahsuplaşma 1 Mayıs’ta yürürlüğe girdi.")
    kartlar_ = [
        ("Saatlik mahsuplaşma", "1 SAAT", ["Üretim ve tüketim EPİAŞ tarafından saatlik mahsuplaştırılır (26. madde).",
                                            "Mesken tesislerinde aylık mahsuplaşma sürer."], YESIL),
        ("Depolama entegrasyonu", "Öz tüketim odaklı", ["Elektriksel güce kadar bütünleşik depolama kurulabilir.",
                                                         "Depodan verilen ihtiyaç fazlasına ödeme yapılmaz; ayrıştırılamıyorsa "
                                                         "tamamı bedelsizdir."], HES),
        ("Güç ve üretim sınırları", "≤ 2 ×", ["Mekanik güç ≤ 2 × elektriksel güç (12.05.2019 sonrası; rüzgâr hariç).",
                                               "Bedelli üretim limiti: yıllık tüketimin 2 katı (meskenler hariç)."], LACI),
        ("Kabul öncesi işletme", "60 gün / 3 yıl", ["Çağrı mektubu veya bağlantı anlaşması olmadan işletilen tesiste ekipman 60 "
                                                     "günde parsel dışına çıkarılır.", "Bu kişilere 3 yıl başvuru yasağı."], KIRMIZI),
        ("Ana ekipman", "Son 5 yıl", ["Panel, invertör, türbin ve batarya son 5 yılda üretilmiş olmalı.",
                                       "5/1-(a) ve (d) istisna; mevcut ekipmanı 5 yılda bir yenileme zorunluluğu değil."], TURUNCU),
    ]
    konum = [(0.45, 1.72), (3.78, 1.72), (7.11, 1.72), (0.45, 3.95), (3.78, 3.95)]
    for (bas, sayi, gov, renk), (x, y) in zip(kartlar_, konum):
        yuvarlak_kutu(s, x, y, 3.2, 2.05, "", dolgu="#FFFFFF", cizgi=renk, cizgi_kalinlik=1.25)
        kutu(s, x + 0.12, y + 0.08, 2.96, 0.3, bas, boyut=10.5, kalin=True, renk=renk)
        kutu(s, x + 0.12, y + 0.42, 2.96, 0.5, [[(sayi, {"boyut": 20, "kalin": True, "renk": renk})]], hizala=PP_ALIGN.CENTER)
        cizgi(s, x + 0.3, y + 0.95, x + 2.9, y + 0.95, renk="#D5DAE1", kalinlik=0.75)
        tb = kutu(s, x + 0.12, y + 1.02, 2.96, 1.0, [[("▪ ", {"renk": renk, "kalin": True}), (g, {})] for g in gov], boyut=9.5)
        for p in tb.text_frame.paragraphs:
            p.space_after = Pt(3)
    not_kutusu(s, 7.11, 3.95, 3.29, 2.05,
               [[("Ne değişti? ", {"kalin": True})],
                [("Model, ticari amaçlı aşırı üretimden öz tüketime odaklandı: saatlik eşleşme, depolamayla öz tüketimin "
                  "artırılması ve şebekeye verilen fazlanın tüketimin 2 katıyla sınırlanması.", {})]], boyut=9)
    kaynak(s, "Elektrik Piyasasında Lisanssız Elektrik Üretim Yönetmeliği (2 Nisan 2026 değişikliği).")


def b_4(s) -> None:
    baslik(s, B_ON, "Mahsuplaşma, İhtiyaç Fazlası ve Satış Limiti")
    mesaj(s, "İhtiyaç fazlası, üretimin o andaki tüketimi aşan kısmıdır. Saatlik mahsuplaşmaya geçişle satış limiti önceki yıl tüketiminin 1 katından 2 katına çıktı; limit aşılırsa mahsuplaşma sürer, satış yapılamaz.")
    alt_baslik(s, 0.45, 1.72, 5.0, "Örnek: saat 13.00, üretim tüketimden fazla")
    for x, bas, deger, renk in ((0.45, "Fabrika tüketimi", "500 kWh", MUREKKEP), (2.2, "GES üretimi", "800 kWh", GES)):
        yuvarlak_kutu(s, x, 2.2, 1.55, 1.0, "", dolgu=ACIK, cizgi=None)
        kutu(s, x + 0.08, 2.25, 1.4, 0.3, bas, boyut=8.5, renk=GRI)
        kutu(s, x + 0.08, 2.55, 1.4, 0.55, [[(deger, {"boyut": 18, "kalin": True, "renk": renk})]])
    ok = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(3.85), Inches(2.55), Inches(0.35), Inches(0.3))
    ok.fill.solid()
    ok.fill.fore_color.rgb = rgb(GRI)
    ok.line.fill.background()
    yuvarlak_kutu(s, 4.3, 2.2, 1.15, 1.0, [[("300 kWh", {"boyut": 15, "kalin": True, "renk": "#FFFFFF"})],
                                           [("ihtiyaç fazlası", {"boyut": 8, "renk": "#FFFFFF"})]], dolgu=YESIL, cizgi=None)
    kutu(s, 0.45, 3.3, 5.0, 0.3, "Formül: GES üretimi − tüketim = ihtiyaç fazlası (800 − 500 = 300 kWh). İllüstratif örnek.",
         boyut=7.5, italik=True, renk=GRI)
    maddeler(s, 0.45, 3.7, 5.0, 1.8, [
        ("Ekonomik sınır:", "aynı noktadaki tesislerde (mesken hariç, 2019 sonrası bağlantı) bir takvim yılında şebekeye verilen "
                            "enerji tüketimin 2 katını aşamaz; aşan kısım YEKDEM’e bedelsiz aktarılır."),
        ("Fiyat:", "PTF, YEKDEM tavanı ve destek oranı Kanun ve Cumhurbaşkanı Kararlarıyla belirlenir; 10 yılı dolanlar için "
                   "CBK 11415 (13 Haziran 2026)."),
    ], boyut=9)
    alt_baslik(s, 5.75, 1.72, 4.65, "Satış limiti: aylıktan saatliğe")
    for y, bas, limit, mad, renk in (
            (2.2, "Aylık mahsuplaşma (eski)", "Önceki yıl tüketimi kadar (1×)",
             ["Limit aşılırsa mahsuplaşma sürer, satış yapılamaz.", "50 kW altı mesken ilişkili tesisler kapsam dışı."], MUREKKEP),
            (4.05, "Saatlik mahsuplaşma (yeni)", "Önceki yıl tüketiminin 2 katı",
             ["Limit aşılırsa mahsuplaşma sürer, satış yapılamaz.", "Mesken ilişkili tüm tesisler kapsam dışı (50 kW sınırı yok)."], YESIL)):
        kart(s, 5.75, y, 4.65, 1.7, bas, [(limit, "")] + [m for m in mad], renk=renk, boyut=8.5, govde_kalin_ilk=False)
    not_kutusu(s, 0.45, 5.75, 9.95, 0.75,
               [[("Sonuç: ", {"kalin": True}),
                 ("Saatlik eşleşme gece ve bulutlu saatlerde şebekeden alınan enerjinin gündüz fazlasıyla mahsup edilmesini "
                  "sınırlıyor; depolama ve tüketim profiline uygun boyutlandırma yatırımın getirisini belirleyen ana unsur oldu.",
                  {})]], boyut=9.5)
    kaynak(s, "Elektrik Piyasasında Lisanssız Elektrik Üretim Yönetmeliği; CBK 11415.")


def b_5(s) -> None:
    baslik(s, B_ON, "Kuruluma Yönelik Kategoriler")
    mesaj(s, "Lisanssız tesisler üç kategoride değerlendirilir: çatı ve cephe (c), aynı ölçüm noktasında öz tüketim (ç) ve arazi GES’i (h). Güç sınırı, ölçüm noktası ve ihtiyaç fazlasının değerlendirilmesi kategoriye göre değişir.")
    satir = [
        ["Temel tanım", "1 MW veya CK ile belirlenen üst sınıra kadar YEK tesisleri", "Üretimin tamamını şebekeye vermeden kullanan, "
         "aynı ölçüm noktasındaki YEK tesisleri", "Belediye, sanayi, tarımsal sulama: sözleşme gücünün 2 katı; diğerleri sözleşme gücü"],
        ["Kurulu güç sınırı", "Tüketim tesisinin sözleşme gücünü aşamaz", "Sayısal üst sınır yok",
         "Sözleşme gücünün 2 katı / sözleşme gücü"],
        ["Ölçüm noktası", "Aynı dağıtım bölgesi zorunlu", "Aynı ölçüm noktası zorunlu",
         "Aynı veya farklı ölçüm noktası; istisnai olarak farklı dağıtım bölgesi"],
        ["İhtiyaç fazlası", "Görevli tedarik şirketi, YEKDEM kapsamında 10 yıl satın alır",
         "Bedelsiz YEKDEM’e katkı; ödeme yapılmaz", "Görevli tedarik şirketi, YEKDEM kapsamında 10 yıl satın alır"],
        ["Mahsuplaşma", "LÜM üzerinden saatlik (mesken hariç); 2× bedelli limit", "Saatlik; fazla enerji bedelsiz",
         "Saatlik; farklı bölgede EPİAŞ (LÜM); 2× bedelli limit"],
        ["Grup oluşturma", "Aynı dağıtım bölgesindeki tüketim tesisleriyle", "Yalnız (h) bendi tesisleriyle; müstakil tüketim eklenemez",
         "Bölge şartı olmadan tüketim veya diğer (h) tesisleriyle"],
    ]
    gf = tablo(s, 0.45, 1.72, [1.45, 2.85, 2.8, 2.85], 0.58, ["Kriter", "c) Çatı ve cephe", "ç) Aynı ölçüm noktası",
                                                             "h) Arazi GES"], satir, boyut=8, baslik_dolgu=LACI,
               sutun_dolgu={1: "#FFF8E1", 2: "#EAF2FB", 3: "#EAF6EF"},
               hizalar=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    t = gf.table
    for j, renk in ((1, TURUNCU), (2, HES), (3, YESIL)):
        c = t.cell(0, j)
        c.fill.solid()
        c.fill.fore_color.rgb = rgb(renk)
    for i in range(1, len(satir) + 1):
        t.cell(i, 0).text_frame.paragraphs[0].runs[0].font.bold = True
    kaynak(s, "Elektrik Piyasasında Lisanssız Elektrik Üretim Yönetmeliği (5. madde bentleri).")


def b_6(s) -> None:
    baslik(s, B_ON, "Kapasite Tahsisi: Tükettiği Yerde Üret")
    mesaj(s, "26 Şubat 2026 düzenlemesiyle kapasite tahsisi “tükettiği yerde üret” yaklaşımına bağlandı. 2026’da öz tüketim projelerine 3.500 MW ayrıldı; iletim seviyesinde 1.500 MWe bölgesel kapasite açıldı.")
    kartlar(s, 1.72, [("3.500 MW", "2026 öz tüketim tahsisi"), ("1.500 MWe", "İletim seviyesi bölgesel kapasite"),
                      ("75 MW", "İletim seviyesi üst sınır (kişi başı)"), ("10 MW", "Dağıtım seviyesi üst sınır")])
    alt_baslik(s, 0.45, 2.72, 5.2, "Öncelik hiyerarşisi")
    for i, (bas, acik, renk, etiket) in enumerate((
            ("Aynı ölçüm noktası (öz tüketim)", "Şebekeye elektrik vermeyen tesis; Md. 5/1-ç.", YESIL, "EN YÜKSEK"),
            ("Altyapı yakınlığı", "Üretim ve tüketim farklı noktada ama aynı trafo veya şebeke seviyesinde.", GES, "ORTA"),
            ("Bölgesel farklılık", "Üretim ve tüketim farklı bölgelerde veya farklı şebeke seviyelerinde.", MOR, "EN DÜŞÜK"))):
        y = 3.15 + i * 0.85
        daire(s, 0.5, y + 0.05, 0.6, str(i + 1), renk, boyut=18)
        yuvarlak_kutu(s, 1.25, y, 4.4, 0.72, "", dolgu="#FFFFFF", cizgi=renk, cizgi_kalinlik=1.25)
        kutu(s, 1.35, y + 0.04, 3.1, 0.66, [[(bas, {"kalin": True, "boyut": 9.5})], [(acik, {"boyut": 8, "renk": GRI})]])
        yuvarlak_kutu(s, 4.5, y + 0.22, 1.05, 0.28, [[(etiket, {"boyut": 7.5, "kalin": True, "renk": "#FFFFFF"})]],
                      dolgu=renk, cizgi=None)
    alt_baslik(s, 5.95, 2.72, 4.45, "Öne çıkan noktalar")
    maddeler(s, 5.95, 3.15, 4.45, 2.6, [
        ("Öncelikli yatırımcılar:", "sanayi tesisleri, ihracat kapasitesi olan sektörler ve içme suyu tesisi kuran belediyeler."),
        ("Mevcut stok:", "sanayicilerin elinde 23,5 GW lisanssız öz tüketim amaçlı kapasite bulunuyor."),
        ("İletim kapasitesi:", "1.500 MWe, bölgelere 0–250 MW aralığında dağıtıldı."),
        ("Başvuru:", "tahsisler, tüketim noktasına yakınlık esasıyla değerlendiriliyor."),
    ], boyut=9)
    not_kutusu(s, 0.45, 5.75, 9.95, 0.75,
               [[("Beklenti: ", {"kalin": True}),
                 ("Bakanlık, sanayicilerin öz tüketim GES yatırımları için kapasitenin yıl başlarında açılmasını sürdürüyor; 2027 "
                  "tahsis takvimi henüz açıklanmadı.", {})]], boyut=9.5)
    kaynak(s, "ETKB; EPDK, 26 Şubat 2026 kapasite tahsis düzenlemesi; Bakan Bayraktar açıklamaları.")


def b_7(s) -> None:
    baslik(s, B_ON, "Depolama Üniteli Lisanssız GES Nasıl Çalışır?")
    mesaj(s, "Depolama, gündüz fazla üretimi saklayıp akşam ve gece kullanarak öz tüketimi artırır. Saatlik mahsuplaşmayla depolamanın değeri arttı; depodan şebekeye verilen fazlaya ise ödeme yapılmaz.")
    # akış şeması
    kutular = {"ges": (4.15, 1.7, 2.5, 0.5, "GÜNEŞ → GES", GES, MUREKKEP),
               "sebeke": (0.45, 2.55, 2.3, 0.6, "ŞEBEKE", YESIL, "#FFFFFF"),
               "fab": (3.75, 2.55, 3.3, 0.6, "FABRİKA / TÜKETİM TESİSİ", MUREKKEP, "#FFFFFF"),
               "bat": (8.1, 2.55, 2.3, 0.6, "BATARYA (DEPOLAMA)", HES, "#FFFFFF")}
    for x, y, w, h, m, dolgu, yazi in kutular.values():
        yuvarlak_kutu(s, x, y, w, h, [[(m, {"kalin": True, "boyut": 10, "renk": yazi})]], dolgu=dolgu, cizgi=None)
    for x1, y1, x2, y2, etiket, renk, ex, ey in (
            (4.15, 1.95, 1.6, 2.55, "fazla üretim", YESIL, 1.7, 1.85), (6.65, 1.95, 9.25, 2.55, "şarj", HES, 8.0, 1.85),
            (5.4, 2.2, 5.4, 2.55, "", MUREKKEP, 0, 0), (2.75, 2.85, 3.75, 2.85, "eksik elektrik", KIRMIZI, 2.65, 3.15),
            (8.1, 2.85, 7.05, 2.85, "deşarj", KIRMIZI, 7.1, 3.15)):
        c = cizgi(s, x1, y1, x2, y2, renk=renk, kalinlik=1.75)
        if etiket:
            kutu(s, ex, ey, 1.4, 0.25, etiket, boyut=8, kalin=True, renk=renk)
    senaryo = [("Gece (üretim = 0)", "Tüketimin tamamı şebekeden.", "Önce bataryadan; boşalınca şebekeden.", MUREKKEP),
               ("Bulutlu (üretim < tüketim)", "GES tüketimde; eksik şebekeden.", "GES + batarya deşarjı; kalan açık şebekeden.", HES),
               ("Öğle (üretim > tüketim)", "Fazla, mahsuplaşmayla şebekeye satılır.", "Fazla önce bataryayı doldurur; kalan şebekeye.", YESIL)]
    kutu(s, 0.45, 3.45, 2.0, 0.3, "Senaryo", boyut=9, kalin=True, renk=GRI)
    kutu(s, 2.6, 3.45, 3.8, 0.3, "Depolama yok", boyut=9, kalin=True, renk=GRI)
    kutu(s, 6.55, 3.45, 3.85, 0.3, "Depolama ile", boyut=9, kalin=True, renk=HES)
    for i, (bas, yok, var, renk) in enumerate(senaryo):
        y = 3.8 + i * 0.68
        yuvarlak_kutu(s, 0.45, y, 2.05, 0.58, [[(bas, {"kalin": True, "boyut": 8.5, "renk": "#FFFFFF"})]], dolgu=renk, cizgi=None)
        yuvarlak_kutu(s, 2.6, y, 3.8, 0.58, [[(yok, {"boyut": 8.5})]], dolgu=ACIK, cizgi=None)
        yuvarlak_kutu(s, 6.55, y, 3.85, 0.58, [[(var, {"boyut": 8.5})]], dolgu="#EAF2FB", cizgi=None)
    not_kutusu(s, 0.45, 5.9, 9.95, 0.6,
               [[("Kural: ", {"kalin": True}),
                 ("Depolama, üretim tesisinin elektriksel gücüne kadar kurulabilir; depodan şebekeye verilen miktar ayrıştırılamıyorsa "
                  "ihtiyaç fazlasının tamamı bedelsiz sayılır.", {})]], boyut=9.5)
    kaynak(s, "Lisanssız Elektrik Üretim Yönetmeliği (2 Nisan 2026); illüstratif şema.")


def b_8(s) -> None:
    baslik(s, B_ON, "YEKDEM Süresi Dolan Lisanssız Tesisler")
    mesaj(s, "11415 sayılı Cumhurbaşkanı Kararı (13 Haziran 2026) 10 yılını dolduran lisanssız tesislerin satış esaslarını belirledi. Lisansa geçiş, AYM iptali sonrası kanun teklifiyle 750 kW ve üzeri için yeniden düzenleniyor.")
    daire(s, 4.55, 1.72, 1.75, "", LACI)
    kutu(s, 4.6, 1.95, 1.65, 1.3, [[("10 yıllık", {"boyut": 10, "renk": "#FFFFFF"})],
                                   [("YEKDEM", {"boyut": 14, "kalin": True, "renk": SARI})],
                                   [("süresi doldu", {"boyut": 10, "renk": "#FFFFFF"})]], hizala=PP_ALIGN.CENTER,
         dikey=MSO_ANCHOR.MIDDLE)
    kart(s, 0.45, 1.72, 3.95, 3.0, "1. Lisans alarak devam", [
        ("Satış:", "piyasa fiyatı (PTF); tavan güncel YEKDEM (TL)."),
        ("Mekanizma:", "PTF > YEKDEM ise fark YEKDEM’e katkı."),
        ("Net fiyat ≈", "min(PTF; güncel YEKDEM)."),
        ("AYM:", "lisans alma bedeli iptal (yürürlük 10.12.2026)."),
        ("Kanun teklifi:", "≥ 750 kW tesisler talep halinde geçebilir; bedel ≤ birim yatırımın %30’u."),
    ], renk=LACI, rozet="1")
    kart(s, 6.45, 1.72, 3.95, 3.0, "2. Lisanssız olarak devam", [
        ("Alıcı:", "görevli tedarik şirketi (alım zorunlu)."),
        ("Fiyat:", "min(PTF; 0,9 × güncel YEKDEM)."),
        ("Aynı ölçüm noktası:", "üretimin tamamı satışa konu olabilir."),
        ("Farklı ölçüm noktası:", "öz tüketim fazlası; miktarı EPDK belirler. 2026: tamamı (Karar 14671)."),
        ("Dağıtım bedeli:", "“Lisanssız Üretici-2” tarifesi kalıcı (Karar 14681)."),
    ], renk=YESIL, rozet="2")
    kutu(s, 4.5, 3.6, 1.85, 1.1, [[("Formül", {"kalin": True, "boyut": 9, "renk": GRI})],
                                  [("min(PTF; YEKDEM)", {"boyut": 9, "kalin": True, "renk": LACI})],
                                  [("vs", {"boyut": 8, "renk": GRI})],
                                  [("min(PTF; 0,9×YEKDEM)", {"boyut": 9, "kalin": True, "renk": YESIL})]], hizala=PP_ALIGN.CENTER)
    alt_baslik(s, 0.45, 4.85, 9.95, "Riskler ve izlenecek konular")
    maddeler(s, 0.45, 5.25, 4.9, 1.3, [
        ("Lisanslı yol:", "kanun teklifinin yasalaşma takvimi ve EPDK’nın bedel düzenlemesi."),
        ("Lisanssız yol:", "farklı ölçüm noktasında 2027 ve sonrası satış miktarının sınırlanma riski."),
    ], boyut=9)
    maddeler(s, 5.5, 5.25, 4.9, 1.3, [
        ("Fiyat:", "%90 YEKDEM tavanı, PTF’nin yüksek olduğu dönemlerde getiriyi sınırlıyor."),
        ("Takvim:", "10 Aralık 2026 AYM eşiği; ilk 10 yılını dolduran tesisler 2026–2027’de artıyor."),
    ], boyut=9)
    kaynak(s, "CBK 11415 (RG 13.06.2026, 33279); EPDK 14613, 14671, 14681 sayılı kararlar; AYM E.2024/133; TBMM 2/4042.")


# ------------------------------------------------------------------ üretim

BOLUMLER = [("Güncel Gelişmeler ve Beklentiler", [a_1, a_2, a_3, a_4, a_5, a_6]),
            ("Lisanssız Elektrik Üretimi", [b_1, b_2, b_3, b_4, b_5, b_6, b_7, b_8])]


def uret(cikti: Path, sablon: Path = VARSAYILAN_SABLON) -> Path:
    prs = Presentation(str(sablon))
    orijinal = list(prs.slides)
    kapak_kalip, icerik_kalip = orijinal[10], orijinal[11]
    for ad, fonksiyonlar in BOLUMLER:
        k = kopyala(prs, kapak_kalip)
        metin_degistir(next(sh for sh in k.shapes if sh.name == "TextBox 11"), ad)
        for f in fonksiyonlar:
            s = kopyala(prs, icerik_kalip)
            temizle(s, ("Title 2", "TextBox 3"))
            f(s)
    lst = prs.slides._sldIdLst
    n = len(orijinal)
    for sld in list(lst)[:n]:
        prs.part.drop_rel(sld.rId)
        lst.remove(sld)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(cikti))
    return cikti


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", type=Path, default=KOK / "cikti" / "Gelismeler_ve_Lisanssiz_2026-12.pptx")
    a = ap.parse_args()
    print("Yazıldı:", uret(a.cikti))


if __name__ == "__main__":
    main()
