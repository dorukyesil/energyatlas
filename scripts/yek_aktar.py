"""EPDK 'Nihai YEK Listesi' Excel dosyasını portal CSV'sine çevirir.

Excel iki tablo içerir: ana liste ve '5346 sayılı Kanunun 6/B hükmü kapsamında yalnızca yerli katkı ilave
fiyatından faydalanacak tesisler'. Dipnotlar ve başlıklar atılır. Çıktı: data/yek_listesi_2026.csv

Kullanım:
    python scripts/yek_aktar.py <yek_listesi.xlsx> [--cikti data/yek_listesi_2026.csv]
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import openpyxl
import pandas as pd

from config import DATA_DIR

# Excel sütun sırası -> CSV adı (başlıktaki dipnot numaraları [n] ve metin değişse de sıraya güvenilir)
SUTUNLAR = [
    "sira", "lisans_no", "entsoe_kodu", "lisans_sahibi", "tesis_adi", "kaynak", "yardimci_kaynak", "tesis_tipi",
    "kurulu_mwm", "yardimci_mwm", "kurulu_mwe", "yekdem_esas_mwe", "unite_sayisi", "yillik_uretim_kwh",
    "giris_tarihi", "son_yararlanma_yili", "yekdem_kacinci_yararlanma", "yerli_katki_son_yil", "yerli_katki_kacinci",
    "yekf1_usd", "yekf1_tl", "yekf2_usd", "yekf2_tl", "yekf_usd", "yekf_tl",
]
SAYISAL = ["kurulu_mwm", "yardimci_mwm", "kurulu_mwe", "yekdem_esas_mwe", "unite_sayisi", "yillik_uretim_kwh",
           "son_yararlanma_yili", "yekdem_kacinci_yararlanma", "yerli_katki_son_yil", "yerli_katki_kacinci",
           "yekf1_usd", "yekf1_tl", "yekf2_usd", "yekf2_tl", "yekf_usd", "yekf_tl"]


def oku(yol: Path) -> pd.DataFrame:
    ws = openpyxl.load_workbook(yol, data_only=True).active
    satirlar, tablo = [], "ana"
    for r in ws.iter_rows(min_row=3, values_only=True):
        ilk = r[0]
        if ilk is None or (isinstance(ilk, str) and not ilk.strip()):
            continue
        metin = str(ilk).strip()
        if metin.upper().startswith("5346 SAYILI KANUN"):
            tablo = "yerli_katki_6b"
            continue
        if re.fullmatch(r"\d+(\.0)?", metin):
            satirlar.append([tablo] + list(r[:len(SUTUNLAR)]))
        else:
            break  # dipnotlar başladı
    df = pd.DataFrame(satirlar, columns=["tablo"] + SUTUNLAR)
    for kolon in SAYISAL:
        df[kolon] = pd.to_numeric(df[kolon], errors="coerce")
    df["giris_tarihi"] = pd.to_datetime(df["giris_tarihi"], errors="coerce")
    df["giris_yili"] = df["giris_tarihi"].dt.year
    for kolon in ["lisans_no", "lisans_sahibi", "tesis_adi", "kaynak", "tesis_tipi"]:
        df[kolon] = df[kolon].astype(str).str.strip()
    df["kaynak_grup"] = df["kaynak"].replace({"Depolamalı Güneş": "Güneş"})
    df["sira"] = pd.to_numeric(df["sira"], errors="coerce").astype(int)
    return df.drop(columns=["entsoe_kodu", "yardimci_kaynak"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx", type=Path)
    ap.add_argument("--cikti", type=Path, default=DATA_DIR / "yek_listesi_2026.csv")
    a = ap.parse_args()
    df = oku(a.xlsx)
    df.to_csv(a.cikti, index=False, encoding="utf-8-sig")
    print(f"Yazıldı: {a.cikti} ({len(df)} tesis; ana: {(df.tablo == 'ana').sum()}, 6/B yalnız yerli katkı: {(df.tablo != 'ana').sum()})")


if __name__ == "__main__":
    main()
