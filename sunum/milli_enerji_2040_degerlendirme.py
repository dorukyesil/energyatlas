"""Milli Enerji 2040: hedefler gerçekçi mi? Tek slaytlık değerlendirme.

Yöntem: her hedef için 2025-2040 arasında gereken yıllık hız hesaplanır ve son yılların gerçekleşen hızıyla
karşılaştırılır (TEİAŞ kurulu güç ve talep, EPDK, ODMD). Değerlendirme ölçeği:
  Ulaşılabilir  : gereken hız, son yıllarda zaten gerçekleşmiş hızla aynı düzeyde.
  Zorlu         : gereken hız son yılların yaklaşık 1,5-2 katı ya da koşullara bağlı (maliyet, finansman).
  Çok zorlu     : gereken hız 2,5 katın üzerinde ya da bugün başlangıç noktası yok denecek kadar küçük.

Kullanım:
    PYTHONPATH=. python sunum/milli_enerji_2040_degerlendirme.py [--cikti sunum/cikti/Milli_Enerji_2040_Degerlendirme.pptx]
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from src.energyatlas import data
from sunum.depolama_slaytlari import GRI, MUREKKEP, kutu, rgb, tablo, temizle, yuvarlak_kutu
from sunum.milli_enerji_2040_slaytlari import LACI, SARI, baslik, kaynak, mesaj
from sunum.uret import VARSAYILAN_SABLON, tr

KOK = Path(__file__).resolve().parent
YIL = 15  # 2025 -> 2040
DURUM = {"Ulaşılabilir": ("#2E8B57", "#E3F2E8"), "Zorlu": ("#C98A00", "#FFF2CC"), "Çok zorlu": ("#C0392B", "#F9E0DD")}


def tarihsel() -> dict:
    k = data.teias_kurulu_guc().set_index("yil")
    ek = k[["toplam_gw", "gunes_gw", "ruzgar_gw"]].diff()
    t = data.teias_talep().set_index("yil")["brut_talep_twh"]
    return {"k": k, "ort": ek.loc[2021:2025].mean(), "rekor": ek.loc[2016:2025].max(), "son": ek.loc[2025],
            "talep_cagr": (t.loc[2025] / t.loc[2016]) ** (1 / 9) - 1}


def satirlar(h: dict) -> list[list[str]]:
    k, ort, rek, son = h["k"], h["ort"], h["rekor"], h["son"]
    top25, gun25, rz25 = k.loc[2025, "toplam_gw"], k.loc[2025, "gunes_gw"], k.loc[2025, "ruzgar_gw"]
    g_top, g_gun, g_rz = (281 - top25) / YIL, (112 - gun25) / YIL, (63 - rz25) / YIL
    talep = (680 / 365) ** (1 / YIL) - 1
    return [
        ["Toplam kurulu güç", f"{tr(top25)} → 281 GW", f"+{tr(g_top, 1)} GW/yıl",
         f"+{tr(ort['toplam_gw'], 1)} (2021–25 ort.); rekor +{tr(rek['toplam_gw'], 1)}", "Zorlu",
         f"Kurulum hızının ~{tr(g_top / ort['toplam_gw'], 1)} katına çıkması; şebeke bağlantı kapasitesi"],
        ["Güneş", f"{tr(gun25)} → 112 GW", f"+{tr(g_gun, 1)} GW/yıl",
         f"+{tr(ort['gunes_gw'], 1)} ort.; 2025’te +{tr(son['gunes_gw'], 1)}", "Ulaşılabilir",
         "Bugünkü hızın korunması; depolama ve kısıntı yönetimi"],
        ["Rüzgâr (6 GW deniz üstü)", f"{tr(rz25)} → 63 GW", f"+{tr(g_rz, 1)} GW/yıl",
         f"+{tr(ort['ruzgar_gw'], 1)} ort.; rekor +{tr(rek['ruzgar_gw'], 1)}", "Çok zorlu",
         f"Hızın ~{tr(g_rz / ort['ruzgar_gw'], 1)} katı; işletmede deniz üstü santral yok"],
        ["Nükleer", "0 → 10 GW", "Akkuyu 4,8 + ≥5 GW", "Akkuyu inşaat aşamasında", "Zorlu",
         "Akkuyu ulaşılabilir; ikinci saha için 15 yıl sınırda"],
        ["Batarya depolama", "~0,5 → 140 GWh", "+9 GWh/yıl", "Lisans + ön lisans ~37 GWh", "Zorlu",
         "Depolamalı ön lisansların yatırıma dönüşmesi; gelir modeli"],
        ["Elektrik talebi", "365 → 680 TWh", f"%{tr(talep * 100, 1)}/yıl", f"%{tr(h['talep_cagr'] * 100, 1)}/yıl (2016–25)",
         "Zorlu", "Yeni yüklere bağlı; mevcut politikalarla 551 TWh"],
        ["Elektrikli araçlar", "0,5 → 17 mn (+3 mn hibrit)", "~1,1 mn EA satışı/yıl", "2025: 192 bin (pazarın %18’i)",
         "Çok zorlu", "Ortalamada tüm otomobil satışlarının elektrikli olması; EPDK orta senaryo 10,6 mn"],
        ["Veri merkezleri", "~0,25 → ~6,3 GW eşd.", "+0,4 GW/yıl", "2030 hedefi 1 GW", "Çok zorlu",
         "Küresel YZ yatırımlarının Türkiye’ye gelmesi; şebeke ve yeşil elektrik"],
        ["Elektrolizör", "pilot → 4–5 GW", "+0,3 GW/yıl", "Strateji: 2035’te 5 GW", "Zorlu",
         "Yeşil hidrojen maliyeti ve uzun vadeli alım güvencesi"],
        ["Elektrikleşme oranı", "→ %36", "–", "Dünya ort. ~%20", "Zorlu",
         "Ulaştırma (%1’in altı → %24) ve binalarda hızlı dönüşüm"],
        ["Petrol ve gaz milli üretim", "%15 → %100", "–", "Gabar ve Sakarya devrede", "Çok zorlu",
         "Yeni keşifler ve yurt dışı varlıklar; fiyat ve jeoloji riski"],
        ["Toplam yatırım", "500 mlr $", "~33 mlr $/yıl", "–", "Zorlu",
         "Uluslararası finansman; YEKA/YEKDEM ve şebeke takvimi"],
    ]


def slayt(slide, kalip) -> None:
    temizle(slide, ("Title 2",))
    baslik(slide, "Hedefler Gerçekçi mi?")
    h = tarihsel()
    sat = satirlar(h)
    sayi = {d: sum(1 for s in sat if s[4] == d) for d in DURUM}
    mesaj(slide, kalip,
          "Hedeflerin yönü doğru ancak iddialı: güneşte bugünkü kurulum hızı hedefe yetiyor; rüzgâr, elektrikli araç, veri "
          "merkezi ve milli üretim hedefleri son yılların 2–3 katı hız ya da henüz oluşmamış pazarlar gerektiriyor.")
    gf = tablo(slide, 0.45, 1.8, [1.62, 1.55, 1.25, 1.95, 0.85, 2.73], 0.3,
               ["Hedef", "2025 → 2040", "Gereken hız", "Son yıllardaki hız", "Değerlendirme", "Kritik koşul"],
               [s[:4] + [s[4], s[5]] for s in sat], boyut=7.5, baslik_dolgu=LACI,
               hizalar=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT])
    t = gf.table
    for i, s in enumerate(sat, start=1):
        yazi, zemin = DURUM[s[4]]
        c = t.cell(i, 4)
        c.fill.solid()
        c.fill.fore_color.rgb = rgb(zemin)
        r = c.text_frame.paragraphs[0].runs[0]
        r.font.bold = True
        r.font.color.rgb = rgb(yazi)
        t.cell(i, 0).text_frame.paragraphs[0].runs[0].font.bold = True

    # özet şeridi
    y = 5.85
    x = 0.45
    for d, (yazi, zemin) in DURUM.items():
        yuvarlak_kutu(slide, x, y, 1.45, 0.42, [[(f"{sayi[d]} ", {"kalin": True, "boyut": 13, "renk": yazi}),
                                                  (d.lower(), {"boyut": 9, "renk": yazi})]],
                      dolgu=zemin, cizgi=None)
        x += 1.55
    kutu(slide, 5.15, 5.8, 5.25, 0.55,
         [[("Genel görüş: ", {"kalin": True}),
           ("Talep hedefi yeni yüklere (EA, veri merkezi, hidrojen) bağlı olduğundan sürücüler gecikirse talep ve "
            "kapasite ihtiyacı birlikte düşer; asıl risk şebeke, depolama ve finansmanın kapasiteye yetişmemesidir.", {})]],
         boyut=8, dikey=MSO_ANCHOR.MIDDLE)
    kaynak(slide, "ETKB, Milli Enerji 2040 (5 Kasım 2026); TEİAŞ kurulu güç ve talep; EPDK; ODMD; Yapay Zekâ Eylem Planı; "
                  "Hidrojen Stratejisi (2023); IEA.",
           "Gereken hız = (2040 hedefi − 2025) / 15 yıl ya da yıllık bileşik büyüme. Değerlendirme bu çalışmanın yorumudur: "
           "ulaşılabilir = bugünkü hızla yakalanabilir; zorlu = 1,5–2 kat hız ya da koşula bağlı; çok zorlu = 2,5 kat üzeri ya "
           "da pazar henüz yok.")


def uret(cikti: Path, sablon: Path = VARSAYILAN_SABLON) -> Path:
    prs = Presentation(str(sablon))
    sl = list(prs.slides)
    kalip = copy.deepcopy(next(s for s in sl[11].shapes if s.name == "TextBox 3")._element)
    lst = prs.slides._sldIdLst
    for i, sld in reversed(list(enumerate(list(lst), start=1))):
        if i != 12:
            prs.part.drop_rel(sld.rId)
            lst.remove(sld)
    slayt(prs.slides[0], kalip)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(cikti))
    return cikti


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", type=Path, default=KOK / "cikti" / "Milli_Enerji_2040_Degerlendirme.pptx")
    a = ap.parse_args()
    print("Yazıldı:", uret(a.cikti))


if __name__ == "__main__":
    main()
