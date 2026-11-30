"""Portaldaki tüm veri setlerini tek Excel çalışma kitabına aktarır (her veri seti ayrı sayfa).

Sayfalar: İçindekiler, portal veri CSV'lerinin her biri (ham veri) ve YEK analizinin türetilmiş tabloları.
"""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from config import DATA_DIR
from src.energyatlas import ui, yek_analiz as ya
from src.energyatlas.data import load_dataset

ADLANDIRMA = {  # sayfa adı (31 karakter sınırı) ve açıklama dışındaki özel adlar
    "yek_listesi_2026": "YEK listesi 2026",
}


def _sayfa_adi(ad: str, kullanilan: set[str]) -> str:
    temel = ADLANDIRMA.get(ad, ad)[:31]
    s, i = temel, 2
    while s in kullanilan:
        suffix = f"_{i}"
        s = temel[: 31 - len(suffix)] + suffix
        i += 1
    kullanilan.add(s)
    return s


def _veri_setleri() -> list[tuple[str, pd.DataFrame, str]]:
    """(sayfa adı kaynağı, tablo, kaynak metni) listesi: data/ klasöründeki tüm CSV'ler."""
    satirlar = []
    for yol in sorted(Path(DATA_DIR).glob("*.csv")):
        try:
            df = load_dataset(yol.stem)
        except Exception:
            df = pd.read_csv(yol, encoding="utf-8-sig")
        satirlar.append((yol.stem, df, ui.TABLO_KAYNAKLARI.get(yol.name, "")))
    return satirlar


def _turetilmis(yek: pd.DataFrame) -> list[tuple[str, pd.DataFrame, str]]:
    kaynak = "EPDK, 2026 Nihai YEK Listesi. Çıkış yılı = son yararlanma yılı + 1."
    cikis = ya.cikis_ozeti(yek)
    takvim = ya.cikis_takvimi(yek)
    return [
        ("YEK çıkış özeti", cikis.rename(columns={"cikis": "Çıkış yılı", "tesis": "Tesis", "mwe": "MWe",
                                                  "pay": "Pay", "kumulatif_pay": "Kümülatif pay"}), kaynak),
        ("YEK çıkış MWe (kaynak)", ya.cikis_pivot(yek, "mwe").reset_index(), kaynak),
        ("YEK çıkış tesis (kaynak)", ya.cikis_pivot(yek, "tesis").reset_index(), kaynak),
        ("YEK çıkış takvimi", takvim, kaynak),
        ("YEK kalan kapasite", ya.kalan_kapasite(yek), kaynak),
        ("YEK kaynak özeti", ya.kaynak_ozeti(yek), kaynak),
        ("YEK fiyat özeti (USD)", ya.fiyat_ozeti(yek), kaynak),
        ("YEK fiyat özeti (TL)", ya.tl_fiyatli(yek), kaynak),
        ("YEK firma 2027", ya.firma_cikis(yek, 2027), kaynak),
        ("YEK büyük firmalar", ya.buyuk_firmalar(yek, 10), kaynak),
    ]


def _tablolar() -> list[tuple[str, pd.DataFrame, str]]:
    yek = load_dataset("yek_listesi_2026")
    return _veri_setleri() + _turetilmis(yek)


def _sutun_genislik(ws, df: pd.DataFrame) -> None:
    for i, kolon in enumerate(df.columns, start=1):
        uzunluk = max([len(str(kolon))] + [len(str(v)) for v in df.iloc[:200, i - 1].tolist()])
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(max(10, uzunluk + 2), 60)


def olustur() -> bytes:
    """Tüm verileri içeren .xlsx çalışma kitabını bayt olarak döndürür."""
    tablolar = _tablolar()
    kullanilan: set[str] = {"İçindekiler"}
    cikti = io.BytesIO()
    with pd.ExcelWriter(cikti, engine="openpyxl") as yazici:
        sayfalar = []
        for ad, df, kaynak in tablolar:
            sayfa = _sayfa_adi(ad, kullanilan)
            df.to_excel(yazici, sheet_name=sayfa, index=False)
            _sutun_genislik(yazici.sheets[sayfa], df)
            sayfalar.append((sayfa, ad, len(df), kaynak))
        ic = pd.DataFrame([
            {"Sayfa": s, "Veri seti": ad, "Satır": n, "Kaynak": k} for s, ad, n, k in sayfalar
        ])
        ic.to_excel(yazici, sheet_name="İçindekiler", index=False, startrow=2)
        ws = yazici.sheets["İçindekiler"]
        ws["A1"] = "Enerji Atlası: portal verileri"
        ws.column_dimensions["A"].width = 26
        ws.column_dimensions["B"].width = 40
        ws.column_dimensions["C"].width = 10
        ws.column_dimensions["D"].width = 90
        yazici.book.move_sheet("İçindekiler", offset=-(len(yazici.book.sheetnames) - 1))
    return cikti.getvalue()
