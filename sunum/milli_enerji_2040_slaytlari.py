"""Milli Enerji 2040: elektrik talebinin dört sürücüsü ve elektrikleşme hedefi (10 slayt, Türkiye özelinde).

Sürücüler: elektrikli araçlar, veri merkezleri, elektrolizör (yeşil hidrojen), ısı pompası ve deniz suyu arıtma.
Rakamlar ETKB'nin 5 Kasım 2026 Milli Enerji 2040 lansmanı (haber kaynakları), EPDK, ODMD, 2026-2030 Yapay Zekâ
Eylem Planı, Türkiye Hidrojen Teknolojileri Stratejisi (2023) ve şirket/proje açıklamalarından derlenmiştir.
"(hesaplama)" ile işaretli değerler bu çalışmada türetilmiştir.

Kullanım:
    PYTHONPATH=. python sunum/milli_enerji_2040_slaytlari.py [--cikti sunum/cikti/Milli_Enerji_2040_Suruculer.pptx]
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from sunum.depolama_slaytlari import GRI, MUREKKEP, cizgi, kutu, metin_degistir, rgb, tablo, temizle, yuvarlak_kutu
from sunum.uret import VARSAYILAN_SABLON, tr

KOK = Path(__file__).resolve().parent
LACI = "#1F3864"
SARI = "#FFC000"
GUNCEL = "#BFBFBF"
HEDEF = "#1F3864"
ACIK = "#F2F2F2"
ON_EK = "Milli Enerji 2040 –"

K_ME = "ETKB, Milli Enerji 2040 lansmanı (5 Kasım 2026)"
K_EPDK_EA = "EPDK, şarj hizmeti piyasası verileri (Ekim 2026)"


# ------------------------------------------------------------------ ortak

def baslik(slide, alt: str) -> None:
    sh = next(s for s in slide.shapes if s.name == "Title 2")
    p = sh.text_frame.paragraphs[0]
    for r in p.runs[1:-1]:
        r._r.getparent().remove(r._r)
    p.runs[0].text = ON_EK
    p.runs[-1].text = f" {alt}"


def mesaj(slide, kalip, metin: str) -> None:
    slide.shapes._spTree.append(copy.deepcopy(kalip))
    metin_degistir(slide.shapes[-1], metin)


def alt_baslik(slide, x, y, w, metin, alt: str = "") -> None:
    kutu(slide, x, y, w, 0.3, metin, boyut=11.5, kalin=True)
    if alt:
        kutu(slide, x, y + 0.3, w, 0.22, alt, boyut=8.5, renk=GRI)
    yy = y + (0.55 if alt else 0.33)
    cizgi(slide, x, yy, x + w, yy, renk=MUREKKEP, kalinlik=0.75)


def kartlar(slide, y, ogeler: list[tuple[str, str]], x0=0.45, toplam_w=9.95, h=0.8) -> None:
    n = len(ogeler)
    ara = 0.15
    w = (toplam_w - ara * (n - 1)) / n
    for i, (deger, etiket) in enumerate(ogeler):
        x = x0 + i * (w + ara)
        s = yuvarlak_kutu(slide, x, y, w, h, "", dolgu=LACI, cizgi=None)
        s.adjustments[0] = 0.1
        kutu(slide, x + 0.15, y + 0.05, w - 0.25, 0.45, [[(deger, {"boyut": 20, "kalin": True, "renk": SARI})]],
             dikey=MSO_ANCHOR.MIDDLE)
        kutu(slide, x + 0.15, y + 0.47, w - 0.25, 0.3, etiket, boyut=9, renk="#FFFFFF")


def maddeler(slide, x, y, w, h, satirlar: list, boyut=9.5) -> None:
    """satır: metin ya da (kalın başlık, metin)."""
    icerik = []
    for s in satirlar:
        if isinstance(s, tuple):
            icerik.append([("▪ ", {"renk": LACI, "kalin": True}), (s[0] + " ", {"kalin": True}), (s[1], {})])
        else:
            icerik.append([("▪ ", {"renk": LACI, "kalin": True}), (s, {})])
    tb = kutu(slide, x, y, w, h, icerik, boyut=boyut)
    for p in tb.text_frame.paragraphs:
        p.space_after = Pt(4)


def not_kutusu(slide, x, y, w, h, satirlar, boyut=9.5) -> None:
    yuvarlak_kutu(slide, x, y, w, h, "", dolgu=ACIK, cizgi=None)
    kutu(slide, x + 0.15, y + 0.05, w - 0.3, h - 0.1, satirlar, boyut=boyut, dikey=MSO_ANCHOR.MIDDLE)


def kaynak(slide, metin: str, dipnot: str = "") -> None:
    if dipnot:
        kutu(slide, 0.45, 6.58, 9.95, 0.26, dipnot, boyut=7.5, italik=True, renk=GRI)
    kutu(slide, 0.45, 6.86, 9.95, 0.28, [[("Kaynak: ", {"kalin": True}), (metin, {})]], boyut=8, italik=True)


def cubuk(slide, x, y, w, h, kategoriler, seriler: list[tuple[str, list, str]], tur=XL_CHART_TYPE.BAR_CLUSTERED,
          bicim="#,##0", lejant=True, gap=40, overlap=-10, etiket_boyut=8.5, ters=True, eksen_max=None):
    cd = CategoryChartData(number_format=bicim)
    cd.categories = kategoriler
    for ad, d, _ in seriler:
        cd.add_series(ad, d)
    gf = slide.shapes.add_chart(tur, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = lejant and len(seriler) > 1
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(8.5)
    ch.font.size = Pt(9)
    pl = ch.plots[0]
    pl.gap_width = gap
    if tur in (XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.COLUMN_CLUSTERED):
        pl.overlap = overlap
    for s, (_, _, renk) in zip(pl.series, seriler):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(renk)
        dl = s.data_labels
        dl.show_value = True
        dl.number_format = bicim
        dl.number_format_is_linked = False
        dl.font.size = Pt(etiket_boyut)
        dl.font.bold = True
        if tur in (XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.COLUMN_CLUSTERED):
            dl.position = XL_LABEL_POSITION.OUTSIDE_END
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    if eksen_max:
        ch.value_axis.maximum_scale = eksen_max
        ch.value_axis.minimum_scale = 0
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(9)
    ca.format.line.color.rgb = rgb("#BFC5CE")
    if ters and tur in (XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.BAR_STACKED):
        ca.reverse_order = True
    return ch


# ------------------------------------------------------------------ 1 genel bakış

SURUCU = [("Elektrikli araçlar", 90.0), ("Veri merkezleri", 55.0), ("Elektrolizör (yeşil hidrojen)", 20.0),
          ("Isı pompası", 8.0), ("Deniz suyu arıtma", 5.0)]


def s_genel(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrik Talebinin Dört Sürücüsü")
    top = sum(v for _, v in SURUCU)
    mesaj(slide, kalip,
          "Milli Enerji 2040 vizyonunda elektrik talebinin 2025’teki 365 TWh’ten 2040’ta 680 TWh’e çıkması hedeflenmektedir "
          "(mevcut politikalarla 551 TWh). Talep artışında elektrikli araçlar, veri merkezleri, elektrolizörler ile ısı pompası "
          "ve deniz suyu arıtma dört ana sürücü olarak öne çıkmaktadır.")
    kartlar(slide, 1.72, [("90 TWh", "Elektrikli araçlar"), ("55 TWh", "Veri merkezleri"),
                          ("20 TWh", "Elektrolizör (yeşil hidrojen)"), ("13 TWh", "Isı pompası (8) ve su arıtma (5)")])

    alt_baslik(slide, 0.45, 2.75, 4.6, "Elektrik talebi (TWh)", "2040: mevcut politikalar ve Milli Enerji 2040 hedefi")
    cubuk(slide, 0.35, 3.35, 4.8, 2.3, ["2025", "2040 mevcut politikalar", "2040 Milli Enerji hedefi"],
          [("Talep", [365, 551, 680], HEDEF)], gap=45, eksen_max=820)

    alt_baslik(slide, 5.6, 2.75, 4.8, "Sürücülerin 2040 elektrik tüketimi (TWh)",
               f"Dört sürücü toplamı {tr(top)} TWh: 2040 talebinin yaklaşık %{tr(top / 680 * 100)}’sı (hesaplama)")
    ch = cubuk(slide, 5.5, 3.35, 4.95, 2.3, [ad for ad, _ in SURUCU], [("2040", [v for _, v in SURUCU], SARI)],
               gap=35, eksen_max=110)
    not_kutusu(slide, 0.45, 5.82, 9.95, 0.68,
               [[("Bugün elektrikli araçların tüketimi yaklaşık 3,5 TWh’tir. ", {}),
                 ("Talep artışının kalan bölümü nüfus (2040: 91,5 milyon), ekonomik büyüme (yıllık ort. %4,4) ve soğutma "
                  "kaynaklı tüketimden gelmektedir; ", {}),
                 ("2040’ta elektrikleşme oranının %36’ya çıkması hedeflenmektedir.", {"kalin": True})]], boyut=9.5)
    kaynak(slide, K_ME + ".")


# ------------------------------------------------------------------ 2-3 elektrikli araçlar

def s_ea_1(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrikli Araçlar (1/2): Mevcut Durum")
    mesaj(slide, kalip,
          "Türkiye’de elektrikli araç sayısı Ekim 2026 itibarıyla 506 bini aşmış, otomobil parkı içindeki payı %2,8’e "
          "ulaşmıştır. 2025’te satılan her 100 otomobilden yaklaşık 18’i elektriklidir; şarj soketi sayısı ise 50 bine "
          "yaklaşmıştır.")
    kartlar(slide, 1.72, [("506 bin", "Elektrikli araç (Ekim 2026)"), ("%2,8", "Otomobil parkındaki pay"),
                          ("49.703", "Şarj soketi (21.628 DC)"), ("3.937 MW", "Şarj altyapısı kurulu gücü")])
    alt_baslik(slide, 0.45, 2.75, 4.6, "Elektrikli araç ve şarj soketi sayısı (bin)", "2026, ay sonu")
    aylar = ["Temmuz", "Ağustos", "Eylül", "Ekim"]
    cubuk(slide, 0.35, 3.35, 4.8, 2.4, aylar,
          [("Elektrikli araç", [464.873, 476.934, 491.492, 506.372], HEDEF),
           ("Şarj soketi", [46.665, 47.908, 48.971, 49.703], SARI)],
          tur=XL_CHART_TYPE.COLUMN_CLUSTERED, bicim="#,##0.0", gap=60, overlap=0, eksen_max=600)
    alt_baslik(slide, 5.6, 2.75, 4.8, "Öne çıkan göstergeler")
    maddeler(slide, 5.6, 3.35, 4.8, 2.45, [
        ("Satış:", "2025’te 191.960 elektrikli otomobil satıldı (+%82); pazar payı %17,7. Elektrikli ve hibrit birlikte "
                   "satışların %44,9’u."),
        ("Büyüme:", "Araç parkı ayda yaklaşık 12–15 bin artıyor; Ekim 2026’da aylık artış 14.880."),
        ("Şarj kullanımı:", "Ekim 2026’da 3,1 milyon şarj işlemi ve 84.548 MWh tüketim (yıllık karşılığı ~1 TWh, hesaplama)."),
        ("Altyapı:", "Soketlerin %44’ü DC hızlı şarj; soket başına ~10 araç."),
    ], boyut=9.5)
    not_kutusu(slide, 0.45, 5.9, 9.95, 0.6,
               [[("Elektrikli araçların bugünkü elektrik tüketimi yaklaşık 3,5 TWh olup ", {}),
                 ("2040 hedefi 90 TWh’tir (yaklaşık 26 kat).", {"kalin": True})]])
    kaynak(slide, f"{K_EPDK_EA}; ODMD (2025 satışları); {K_ME}.")


def s_ea_2(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrikli Araçlar (2/2): 2040 Hedefi ve Gereksinimler")
    mesaj(slide, kalip,
          "2040’ta 41 milyonluk araç parkının yaklaşık yarısının (20 milyon) elektrikli ve hibrit olması, en az 1,5 milyon "
          "şarj soketi ve 28 milyar dolarlık şarj yatırımı hedeflenmektedir. Elektrikli araçlar 90 TWh ile 2040 talebinin "
          "yaklaşık %13’ünü oluşturacaktır.")
    kartlar(slide, 1.72, [("20 milyon", "Elektrikli ve hibrit araç"), ("1,5 milyon", "Şarj soketi"),
                          ("28 mlr $", "Şarj altyapısı yatırımı"), ("90 TWh", "Yıllık elektrik tüketimi")])
    alt_baslik(slide, 0.45, 2.75, 4.6, "2040 elektrikli araç parkı (milyon)", "Toplam 20 milyon; 41 milyonluk parkın yaklaşık yarısı")
    cubuk(slide, 0.35, 3.35, 4.8, 1.75, ["Elektrikli binek", "Elektrikli ticari", "Hibrit"],
          [("2040", [14.5, 2.25, 3.0], HEDEF)], bicim="#,##0.0", gap=35, eksen_max=18)
    kutu(slide, 0.45, 5.08, 4.6, 0.3, "Binek 14–15 milyon, ticari 2–2,5 milyon: aralık ortası gösterilmiştir.",
         boyut=7.5, italik=True, renk=GRI)
    alt_baslik(slide, 5.6, 2.75, 4.8, "Şarj altyapısı ve düzenleme")
    maddeler(slide, 5.6, 3.35, 4.8, 2.2, [
        ("Soket hedefi:", "en az 1,5 milyon; ~1 milyonu ev ve iş yerlerinde, ~500 bini ticari tesislerde (bugün 49,7 bin)."),
        ("EPDK projeksiyonu:", "2026 raporunda orta senaryo 2040 için 10,6 milyon elektrikli araç öngörüyor; hedefe ulaşmak "
                               "için daha hızlı bir dönüşüm gerekiyor."),
        ("Şarj Hizmeti Yönetmeliği:", "zamana/yoğunluğa göre esnek tarife, tüm markalara hizmet zorunluluğu, site ve apartman "
                                       "otoparklarında şarj."),
    ], boyut=9.5)
    not_kutusu(slide, 0.45, 5.55, 9.95, 0.95,
               [[("Şebeke etkisi: ", {"kalin": True}),
                 ("90 TWh, bugünkü toplam talebin yaklaşık dörtte biri büyüklüğündedir (hesaplama). Akıllı şarj, zamana bağlı "
                  "tarifeler ve araçtan şebekeye (V2G) uygulamaları, şarj yükünün puant saatlerden kaydırılması ve güneş "
                  "üretimiyle eşleşmesi için kritik olacaktır.", {})]])
    kaynak(slide, f"{K_ME}; EPDK, Elektrikli Araç ve Şarj Altyapısı Projeksiyonu (2026); EPDK şarj hizmeti düzenlemeleri.")


# ------------------------------------------------------------------ 4-5 veri merkezleri

def s_vm_1(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Veri Merkezleri (1/2): Mevcut Durum ve Projeler")
    mesaj(slide, kalip,
          "Türkiye’nin veri merkezi kapasitesi yaklaşık 250 MW seviyesindedir. 2026–2030 Yapay Zekâ Eylem Planı ile "
          "kapasitenin 2030’a kadar en az 1 GW’a çıkarılması ve 10 milyar dolarlık yatırım çekilmesi hedeflenmekte; "
          "yatırımlar özellikle Ankara’da yoğunlaşmaktadır.")
    kartlar(slide, 1.72, [("~250 MW", "Mevcut kapasite"), ("≥1 GW", "2030 hedefi (YZ Eylem Planı)"),
                          ("10 mlr $", "Yatırım hedefi"), ("10 TWh/yıl", "Düşük karbonlu elektrik alım hedefi")])
    alt_baslik(slide, 0.45, 2.75, 9.95, "Öne çıkan veri merkezi yatırımları")
    satir = [
        ["Turkcell – Google Cloud", "Hiper ölçekli bulut bölgesi", "Google 2 mlr $, Turkcell 1 mlr $", "Planlama"],
        ["Khazna (BAE)", "Ankara Başkent OSB, YZ’ye hazır kampüs", "100 MW’a kadar", "Planlama"],
        ["Trendyol – Castle", "Ankara Data Hub", "48 MW BT, 500 mn $", "Yatırım"],
        ["Rönesans ortaklığı", "İlk faz, 10 bin m² üzeri beyaz alan", "22 MW+ BT", "2028"],
        ["TÜRKSAT", "Gölbaşı veri merkezi", "18 MW BT, 1.630 kabinet", "Yatırım"],
        ["Equinix", "İstanbul IL3", "Kapasite genişlemesi", "2026 3Ç"],
    ]
    tablo(slide, 0.45, 3.2, [2.2, 3.6, 2.7, 1.45], 0.33, ["Yatırımcı", "Proje", "Kapasite / tutar", "Durum"], satir,
          boyut=9, baslik_dolgu=LACI, hizalar=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER])
    not_kutusu(slide, 0.45, 5.65, 9.95, 0.85,
               [[("Not: ", {"kalin": True}),
                 ("Kapasite rakamları kaynaklarda farklı ölçülerle verilmektedir (BT yükü ile tesis gücü). 1 GW hedefi, "
                  "bugünkü kapasitenin yaklaşık 4 katıdır. Projelerin çoğu planlama veya yatırım aşamasındadır; tarih ve "
                  "kapasiteler şirket açıklamalarına dayanır.", {})]], boyut=9)
    kaynak(slide, "2026–2030 Yapay Zekâ Eylem Planı (18 Ağustos 2026); EY Türkiye veri merkezi pazarı (Eylül 2026); şirket ve "
                  "basın açıklamaları.")


def s_vm_2(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Veri Merkezleri (2/2): 2040 Talebi ve Potansiyel")
    yuk = 55_000 / 8_760
    mesaj(slide, kalip,
          f"Milli Enerji 2040’ta veri merkezleri için öngörülen 55 TWh ek talep, kesintisiz çalışan yaklaşık {tr(yuk, 1)} GW’lık "
          f"bir yüke karşılık gelir; bu, bugünkü kapasitenin 25 katından fazladır.")
    kartlar(slide, 1.72, [("55 TWh", "2040 ek elektrik talebi"), (f"~{tr(yuk, 1)} GW", "Eşdeğer sürekli yük (hesaplama)"),
                          ("%8", "2040 talebi içindeki pay (hesaplama)"), ("945 TWh", "Dünya veri merkezi talebi, 2030 (IEA)")])
    alt_baslik(slide, 0.45, 2.75, 4.6, "Veri merkezi kapasitesi (GW)", "2040: 55 TWh’in sürekli yük karşılığı (hesaplama)")
    cubuk(slide, 0.35, 3.35, 4.8, 2.25, ["2025 (mevcut)", "2030 (YZ Eylem Planı)", "2040 (Milli Enerji, eşdeğer)"],
          [("GW", [0.25, 1.0, round(yuk, 1)], HEDEF)], bicim="#,##0.0", gap=40, eksen_max=8)
    alt_baslik(slide, 5.6, 2.75, 4.8, "Türkiye için öne çıkan konular")
    maddeler(slide, 5.6, 3.35, 4.8, 2.3, [
        ("Konum:", "Avrupa, Orta Doğu ve Orta Asya arasında bağlantı noktası; bölgesel bulut ve YZ hizmetleri için talep."),
        ("Enerji:", "Düşük karbonlu elektrik ihtiyacı; Eylem Planı yıllık en az 10 TWh düşük karbonlu alım anlaşması "
                    "hedefliyor (yenilenebilir PPA)."),
        ("Şebeke:", "Yüksek ve yoğun yükler için iletim bağlantı kapasitesi ve bölge planlaması belirleyici."),
        ("Soğutma:", "YZ sunucularıyla artan güç yoğunluğu, su ve soğutma verimliliğini öne çıkarıyor."),
    ], boyut=9.5)
    not_kutusu(slide, 0.45, 5.75, 9.95, 0.75,
               [[("Küresel bağlam: ", {"kalin": True}),
                 ("IEA’ya göre dünya veri merkezlerinin elektrik tüketimi 2024’te yaklaşık 415 TWh iken (küresel tüketimin "
                  "%1,5’i) 2030’da yaklaşık 945 TWh’e ulaşacaktır.", {})]], boyut=9.5)
    kaynak(slide, f"{K_ME}; 2026–2030 Yapay Zekâ Eylem Planı; IEA, Energy and AI (2025).",
           "Sürekli yük = 55.000 GWh / 8.760 saat. Gerçek kurulu kapasite, kullanım oranına bağlı olarak daha yüksek olur.")


# ------------------------------------------------------------------ 6-7 elektrolizör

def s_h2_1(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrolizör (1/2): Bugün Neden Yok?")
    mesaj(slide, kalip,
          "Türkiye’de elektrolizör kapasitesi bugün pilot ölçektedir (kW–MW). Yeşil hidrojenin maliyeti, alım güvencesi "
          "eksikliği ve düzenleyici çerçevenin henüz oluşmaması ticari yatırımları sınırlamaktadır; 2023 Hidrojen Stratejisi "
          "2030’da 2 GW elektrolizör kapasitesini hedeflemektedir.")
    kartlar(slide, 1.72, [("Pilot", "Bugünkü ölçek (kW–MW)"), ("2 GW", "2030 elektrolizör hedefi"),
                          ("5 GW", "2035 hedefi"), ("70 GW", "2053 hedefi")])
    alt_baslik(slide, 0.45, 2.75, 4.8, "Ticari ölçeğe geçişin önündeki engeller")
    maddeler(slide, 0.45, 3.3, 4.8, 2.5, [
        ("Maliyet:", "Yeşil hidrojen, doğal gazdan üretilen gri hidrojenin birkaç katı maliyetlidir; 1 kg hidrojen için "
                     "yaklaşık 50–55 kWh elektrik gerekir, elektrik fiyatı belirleyicidir."),
        ("Talep:", "Rafineri, gübre ve çelik gibi kullanıcılarla uzun vadeli alım sözleşmeleri henüz yok."),
        ("Düzenleme:", "Sertifikasyon (yeşil hidrojen garantisi), şebekeden elektrik kullanımı ve doğal gaza karıştırma "
                       "kuralları gelişme aşamasında."),
        ("Altyapı:", "Depolama, taşıma ve boru hattı uyumu için yatırım gerekiyor."),
    ], boyut=9.5)
    alt_baslik(slide, 5.6, 2.75, 4.8, "Mevcut ve planlanan projeler")
    satir = [["Güney Marmara Hidrojen Vadisi (Bandırma)", "30 kW PEM pilot; 4 MW tesis planı (~500 t/yıl)"],
             ["TÜBİTAK MAM", "İlk yerli PEM elektrolizör; MW ölçeği hedefi"],
             ["Tüpraş", "20 MW pilot elektrolizör; 2028–30"],
             ["Biga Hydrogen (Manisa OSB)", "İlk elektrolizör fabrikası"]]
    tablo(slide, 5.6, 3.3, [2.2, 2.6], 0.5, ["Proje", "Kapsam"], satir, boyut=8.5, baslik_dolgu=LACI,
          hizalar=[PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    not_kutusu(slide, 0.45, 5.85, 9.95, 0.65,
               [[("Bandırma projesi Eti Maden ve Enerjisa ortak finansmanıyla, TÜBİTAK MAM ve ASPİLSAN tarafından "
                  "yürütülmektedir; üretilen hidrojenin doğal gaz santralinde kullanılması hedeflenmektedir.", {})]], boyut=9)
    kaynak(slide, "ETKB, Türkiye Hidrojen Teknolojileri Stratejisi ve Yol Haritası (Ocak 2023); GMKA; TÜBİTAK MAM; şirket "
                  "açıklamaları.")


def s_h2_2(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrolizör (2/2): Yol Haritası ve 2040")
    gw_alt, gw_ust = 20_000 / 5_000, 20_000 / 4_000
    ton = 20_000 / 55  # bin ton (GWh / kWh/kg)
    mesaj(slide, kalip,
          f"Milli Enerji 2040’ta yeşil hidrojen için öngörülen 20 TWh elektrik talebi, yaklaşık {tr(gw_alt)}–{tr(gw_ust)} GW "
          f"elektrolizör kapasitesine ve yılda {tr(ton)} bin ton hidrojen üretimine karşılık gelir.")
    kartlar(slide, 1.72, [("20 TWh", "2040 elektrik talebi"), (f"{tr(gw_alt)}–{tr(gw_ust)} GW", "Elektrolizör karşılığı (hesaplama)"),
                          (f"~{tr(ton)} bin t", "Yıllık hidrojen (hesaplama)"), ("<2,4 $/kg", "2035 maliyet hedefi")])
    alt_baslik(slide, 0.45, 2.75, 4.6, "Elektrolizör kurulu güç hedefleri (GW)", "Türkiye Hidrojen Stratejisi (2023)")
    cubuk(slide, 0.35, 3.35, 4.8, 2.3, ["2030", "2035", "2053"], [("GW", [2, 5, 70], HEDEF)],
          tur=XL_CHART_TYPE.COLUMN_CLUSTERED, gap=60, eksen_max=80)
    alt_baslik(slide, 5.6, 2.75, 4.8, "Nasıl gerçekleşecek?")
    maddeler(slide, 5.6, 3.35, 4.8, 2.35, [
        ("Kullanım alanları:", "rafineri (Tüpraş), amonyak ve gübre, çelik ve doğal gaza karıştırma."),
        ("Maliyet hedefi:", "2035’e kadar <2,4 $/kg, 2053’e kadar <1,2 $/kg yeşil hidrojen."),
        ("Karıştırma:", "2053 sonuna kadar doğal gazda %12 hidrojen ve %30 sentetik metan."),
        ("Dış ticaret:", "AB Sınırda Karbon Düzenlemesi, ihracatçı sanayide düşük karbonlu hidrojene talep yaratıyor."),
        ("Yerli teknoloji:", "yerli elektrolizör ve yakıt hücresi Ar-Ge’si, sertifika programları."),
    ], boyut=9.5)
    kaynak(slide, f"{K_ME}; ETKB, Türkiye Hidrojen Teknolojileri Stratejisi ve Yol Haritası (2023).",
           "Hesaplama: 20 TWh elektrik, yılda 4.000–5.000 saat çalışma ve 55 kWh/kg hidrojen varsayımıyla.")


# ------------------------------------------------------------------ 8 ısı pompası ve su arıtma

def s_isi(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Isı Pompası ve Deniz Suyu Arıtma")
    mesaj(slide, kalip,
          "Milli Enerji 2040’ta ısı pompaları için 8 TWh, deniz suyu arıtma için 5 TWh elektrik talebi öngörülmektedir. "
          "Isı pompası dönüşümünün yaklaşık 1,7 milyon doğal gaz abonesine eşdeğer olması, belediye suyunun yaklaşık "
          "%10’unun deniz suyundan karşılanması hedeflenmektedir.")
    kartlar(slide, 1.72, [("8 TWh", "Isı pompası, 2040"), ("1,7 milyon", "Doğal gaz abonesine eşdeğer dönüşüm"),
                          ("5 TWh", "Deniz suyu arıtma, 2040"), ("%10", "Belediye suyunda deniz suyu payı")])
    for x0, bas, satirlar in (
            (0.45, "Isı pompası", [
                ("Hedef:", "özellikle kırsalda ve doğal gaz şebekesi olmayan bölgelerde ısıtmanın elektriğe geçmesi."),
                ("Pazar:", "2025 satışları 20–50 bin adet aralığında (kaynaklar farklı); yıllık %50’nin üzerinde büyüme."),
                ("Beklenti:", "Sektör 2026 için daha yüksek satış hedefliyor (ör. Baymak 80 bin adet)."),
                ("Gereksinim:", "Teşvik ve finansman modeli, bina yalıtımı ve elektrik tarifesi yapısı belirleyici."),
            ]),
            (5.6, "Deniz suyu arıtma", [
                ("Gerekçe:", "Kişi başı tatlı su miktarı dünya ortalamasının altında; kıyı kentlerinde dönemsel su sıkıntısı."),
                ("Örnek:", "Bodrum’da kamu tesisi: günlük 12 bin m³ içme suyu, yaklaşık 60 bin kişi."),
                ("Elektrik yoğunluğu:", "Membran tesislerinde işletme maliyetinin %65–69’u elektrik."),
                ("Fırsat:", "Yenilenebilir enerjiyle entegrasyon ve esnek çalışma ile maliyet düşürme."),
            ])):
        alt_baslik(slide, x0, 2.75, 4.8, bas)
        maddeler(slide, x0, 3.3, 4.8, 2.6, satirlar, boyut=9.5)
    not_kutusu(slide, 0.45, 5.95, 9.95, 0.55,
               [[("İki kalem birlikte 13 TWh ile 2040 talebinin yaklaşık %2’sini oluşturur (hesaplama); ", {}),
                 ("doğal gaz ithalatının azaltılmasına doğrudan katkı sağlar.", {"kalin": True})]], boyut=9.5)
    kaynak(slide, f"{K_ME}; sektör açıklamaları (ısı pompası pazarı); İTÜ membran tesisi maliyet çalışması; yerel basın "
                  "(Bodrum).")


# ------------------------------------------------------------------ 9-10 elektrikleşme

def s_el_1(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrikleşme (1/2): Sektörel Hedefler")
    mesaj(slide, kalip,
          "Milli Enerji 2040 ile nihai enerji tüketiminde elektrikleşme oranının %36’ya çıkarılması hedeflenmektedir. En "
          "hızlı dönüşüm ulaştırmada beklenmekte (%1’in altından %24’e); sanayide %33’e, konutta %30’a yükselmesi "
          "öngörülmektedir.")
    kartlar(slide, 1.72, [("%36", "2040 elektrikleşme oranı"), ("%35", "2035 önerisi (COP31)"),
                          ("%24", "Ulaştırma, 2040"), ("%33 / %30", "Sanayi / konut, 2040")])
    alt_baslik(slide, 0.45, 2.75, 4.8, "Sektörel elektrikleşme (%)", "Nihai enerji tüketiminde elektriğin payı")
    ch = cubuk(slide, 0.35, 3.35, 5.0, 2.55, ["Ulaştırma", "Sanayi", "Konut"],
               [("Güncel", [0.5, 28, 22], GUNCEL), ("2040", [24, 33, 30], HEDEF)], bicim='"%"0', gap=50, overlap=-5,
               eksen_max=40)
    ch.plots[0].series[0].points[0].data_label.text_frame.text = "%1’in altı"
    alt_baslik(slide, 5.6, 2.75, 4.8, "Dönüşümü sağlayacak araçlar")
    maddeler(slide, 5.6, 3.35, 4.8, 2.55, [
        ("Ulaştırma:", "20 milyon elektrikli ve hibrit araç, 1,5 milyon şarj soketi; raylı sistem ve elektrikli toplu taşıma."),
        ("Sanayi:", "ısı pompaları ve elektrikli ısıtma, elektrikli fırınlar, yeşil hidrojen için elektrolizörler."),
        ("Konut ve binalar:", "ısı pompası (1,7 milyon aboneye eşdeğer), elektrikli pişirme, verimlilik."),
        ("Destekleyici:", "veri merkezleri ve deniz suyu arıtma gibi yeni elektrik kullanımları."),
    ], boyut=9.5)
    kaynak(slide, K_ME + ".", "Güncel: lansmanda verilen son değerler. Ulaştırma güncel değeri '%1’in altı' olarak açıklanmıştır.")


def s_el_2(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Elektrikleşme (2/2): Fosil Yakıt İkamesi")
    mesaj(slide, kalip,
          "Elektrikleşme, daha fazla elektrik tüketirken daha az birincil enerji kullanılmasını sağlar: 2040’ta elektrik "
          "talebi mevcut politikalara göre %23 daha yüksek olurken birincil enerji talebinin %13, petrol tüketiminin %40, "
          "doğal gaz tüketiminin %26 daha düşük olması hedeflenmektedir.")
    kartlar(slide, 1.72, [("199 Mtep", "2040 birincil enerji (mevcut pol. 230)"), ("718 bin v/g", "Petrol (mevcut pol. 1.192)"),
                          ("57 mlr m³", "Doğal gaz (mevcut pol. 77)"), ("-%40", "Enerji yoğunluğu, 2025–2040")])
    alt_baslik(slide, 0.45, 2.75, 9.95, "2040: mevcut politikalar ve Milli Enerji 2040 karşılaştırması",
               "Mevcut politikalar = 100")
    kalemler = [("Elektrik talebi (TWh)", 551, 680), ("Birincil enerji (Mtep)", 230, 199),
                ("Petrol (bin varil/gün)", 1192, 718), ("Doğal gaz (milyar m³)", 77, 57)]
    cubuk(slide, 0.35, 3.35, 6.1, 2.55, [k for k, *_ in kalemler],
          [("Mevcut politikalar", [100.0] * 4, GUNCEL),
           ("Milli Enerji 2040", [round(h / m * 100) for _, m, h in kalemler], HEDEF)],
          bicim="#,##0", gap=45, overlap=-5, eksen_max=135)
    satir = [[k, tr(m), tr(h), f"{'+' if h > m else ''}%{tr((h / m - 1) * 100)}".replace("%-", "-%")] for k, m, h in kalemler]
    tablo(slide, 6.65, 3.45, [1.55, 0.7, 0.75, 0.6], 0.38, ["2040", "Mevcut pol.", "Milli Enerji", "Fark"], satir,
          boyut=8.5, baslik_dolgu=LACI, hizalar=[PP_ALIGN.LEFT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT, PP_ALIGN.RIGHT])
    not_kutusu(slide, 0.45, 5.95, 9.95, 0.55,
               [[("Enerjide dışa bağımlılığın bugünkü %67–68 seviyesinden 2030’da %50’nin altına indirilmesi hedeflenmektedir. ",
                  {}), ("2025 birincil enerji talebi: 171 Mtep.", {"kalin": True})]], boyut=9.5)
    kaynak(slide, K_ME + ".", "Farklar 2040 yılı için mevcut politikalar senaryosuna göredir (hesaplama).")


SLAYTLAR = [s_genel, s_ea_1, s_ea_2, s_vm_1, s_vm_2, s_h2_1, s_h2_2, s_isi, s_el_1, s_el_2]


def uret(cikti: Path, sablon: Path = VARSAYILAN_SABLON) -> Path:
    prs = Presentation(str(sablon))
    sl = list(prs.slides)
    kalip = copy.deepcopy(next(s for s in sl[11].shapes if s.name == "TextBox 3")._element)
    uygun = [i for i, s in enumerate(sl, start=1) if any(sh.name == "Title 2" for sh in s.shapes)]
    secili = set(uygun[:len(SLAYTLAR)])
    if len(secili) < len(SLAYTLAR):
        raise RuntimeError("Şablonda yeterli başlıklı slayt yok.")
    lst = prs.slides._sldIdLst
    for i, sld in reversed(list(enumerate(list(lst), start=1))):
        if i not in secili:
            prs.part.drop_rel(sld.rId)
            lst.remove(sld)
    for slide, f in zip(prs.slides, SLAYTLAR):
        f(slide, kalip)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(cikti))
    return cikti


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", type=Path, default=KOK / "cikti" / "Milli_Enerji_2040_Suruculer.pptx")
    a = ap.parse_args()
    print("Yazıldı:", uret(a.cikti))


if __name__ == "__main__":
    main()
