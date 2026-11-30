"""YEK listesi analizleri: YEKDEM çıkış takvimi, kaynak dağılımı, fiyatlar ve firmalar.

Saf pandas (Streamlit'ten bağımsız). Girdi: data/yek_listesi_2026.csv (scripts/yek_aktar.py).

Tanımlar:
  * Son yararlanma yılı: tesisin YEKDEM'den yararlanabileceği SON takvim yılı (listenin [12] numaralı dipnotu).
  * Çıkış yılı = son yararlanma yılı + 1: tesisin YEKDEM dışında kaldığı ilk yıl.
    Örnek: son yararlanma yılı 2026 olan tesis, 2027 itibarıyla YEKDEM'den çıkar.
  * Ana liste: asıl YEKDEM listesi. 6/B tablosu: yalnızca yerli katkı ilave fiyatından yararlanan tesisler (ayrı tutulur).
"""

from __future__ import annotations

import pandas as pd

KAYNAK_SIRASI = ["Rüzgar", "Hidroelektrik", "Biyokütle", "Jeotermal", "Güneş"]
SON_YIL_GRUBU = 2031  # bu yıl ve sonrası tek grupta ("2032 ve sonrası" için çıkış yılı eşiği)


def ana(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["tablo"] == "ana"].copy()


def kisa_ad(ad: str) -> str:
    """Okunaklı şirket adı: 'ANONİM ŞİRKETİ' -> 'A.Ş.', 'LİMİTED ŞİRKETİ' -> 'LTD. ŞTİ.'."""
    s = str(ad).strip()
    for eski, yeni in (("ANONİM ŞİRKETİ", "A.Ş."), ("LİMİTED ŞİRKETİ", "LTD. ŞTİ."), ("ANONIM ŞIRKETI", "A.Ş.")):
        s = s.replace(eski, yeni)
    return " ".join(s.split())


def ozet(df: pd.DataFrame) -> dict:
    a = ana(df)
    return {
        "tesis": int(len(a)),
        "mwe": float(a["kurulu_mwe"].sum()),
        "yekdem_esas_mwe": float(a["yekdem_esas_mwe"].sum()),
        "firma": int(a["lisans_sahibi"].nunique()),
        "kaynak_sayisi": int(a["kaynak_grup"].nunique()),
    }


def kaynak_ozeti(df: pd.DataFrame) -> pd.DataFrame:
    a = ana(df)
    g = a.groupby("kaynak_grup").agg(tesis=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum"),
                                    ort_mwe=("kurulu_mwe", "mean")).reset_index()
    g["pay"] = g["mwe"] / g["mwe"].sum()
    return g.sort_values("mwe", ascending=False).reset_index(drop=True)


def cikis_yili(df: pd.DataFrame) -> pd.Series:
    return df["son_yararlanma_yili"].astype(int) + 1


def cikis_takvimi(df: pd.DataFrame, gruplama_esigi: int = SON_YIL_GRUBU + 1) -> pd.DataFrame:
    """Çıkış yılı ve kaynak bazında tesis sayısı ve MWe. `gruplama_esigi` ve sonrası tek satırda ('2032+') toplanır.

    Döner: cikis (str etiket), cikis_yili (int; grup için eşik), kaynak_grup, tesis, mwe.
    """
    a = ana(df)
    a["cikis"] = cikis_yili(a)
    a["etiket"] = a["cikis"].map(lambda y: f"{gruplama_esigi}+" if y >= gruplama_esigi else str(y))
    g = a.groupby(["etiket", "kaynak_grup"]).agg(tesis=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum")).reset_index()
    sira = {e: (gruplama_esigi if e.endswith("+") else int(e)) for e in g["etiket"].unique()}
    g["cikis_yili"] = g["etiket"].map(sira)
    return g.sort_values(["cikis_yili", "kaynak_grup"]).rename(columns={"etiket": "cikis"}).reset_index(drop=True)


def cikis_ozeti(df: pd.DataFrame, gruplama_esigi: int = SON_YIL_GRUBU + 1) -> pd.DataFrame:
    """Çıkış yılı bazında toplam tesis ve MWe, kümülatif pay."""
    t = cikis_takvimi(df, gruplama_esigi)
    g = t.groupby(["cikis", "cikis_yili"], as_index=False).agg(tesis=("tesis", "sum"), mwe=("mwe", "sum"))
    g = g.sort_values("cikis_yili").reset_index(drop=True)
    toplam = g["mwe"].sum()
    g["pay"] = g["mwe"] / toplam
    g["kumulatif_pay"] = g["pay"].cumsum()
    return g


def cikis_pivot(df: pd.DataFrame, deger: str = "mwe", gruplama_esigi: int = SON_YIL_GRUBU + 1) -> pd.DataFrame:
    """Satır: çıkış yılı, sütun: kaynak, değer: tesis ya da mwe; sağda toplam."""
    t = cikis_takvimi(df, gruplama_esigi)
    p = t.pivot_table(index=["cikis", "cikis_yili"], columns="kaynak_grup", values=deger, aggfunc="sum", fill_value=0)
    p = p.reindex(columns=[k for k in KAYNAK_SIRASI if k in p.columns])
    p["Toplam"] = p.sum(axis=1)
    return p.reset_index().sort_values("cikis_yili").drop(columns="cikis_yili").set_index("cikis")


def kalan_kapasite(df: pd.DataFrame, ilk: int = 2026, son: int | None = None) -> pd.DataFrame:
    """Her yıl için o yıl YEKDEM'den hâlâ yararlanabilen (son yararlanma yılı >= yıl) tesis ve MWe."""
    a = ana(df)
    son = son or int(a["son_yararlanma_yili"].max())
    satirlar = []
    for y in range(ilk, son + 2):
        k = a[a["son_yararlanma_yili"] >= y]
        satirlar.append({"yil": y, "tesis": int(len(k)), "mwe": float(k["kurulu_mwe"].sum())})
    return pd.DataFrame(satirlar)


def firma_cikis(df: pd.DataFrame, cikis: int) -> pd.DataFrame:
    """Belirli yıl YEKDEM'den çıkan tesisleri lisans sahibine göre toplar (büyükten küçüğe)."""
    a = ana(df)
    k = a[cikis_yili(a) == int(cikis)]
    g = (k.groupby("lisans_sahibi")
         .agg(tesis=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum"),
              kaynaklar=("kaynak_grup", lambda s: ", ".join(sorted(set(s)))),
              tesisler=("tesis_adi", lambda s: ", ".join(sorted(s))))
         .reset_index().sort_values("mwe", ascending=False).reset_index(drop=True))
    g["lisans_sahibi"] = g["lisans_sahibi"].map(kisa_ad)
    return g


def tesis_listesi_cikis(df: pd.DataFrame, cikis: int) -> pd.DataFrame:
    a = ana(df)
    k = a[cikis_yili(a) == int(cikis)].copy()
    k["lisans_sahibi"] = k["lisans_sahibi"].map(kisa_ad)
    return k.sort_values("kurulu_mwe", ascending=False)


def fiyat_ozeti(df: pd.DataFrame) -> pd.DataFrame:
    """Kaynak bazında dolar fiyatlı tesislerin uygulanan toplam fiyatı (YEKF, USD cent/kWh).

    Kapasite ağırlıklı ortalama, en düşük, en yüksek; yerli katkı ilave fiyatı (YEKF2) bildirilen tesis sayısı.
    """
    a = ana(df)
    u = a[a["yekf_usd"].notna()].copy()
    u["agirlik"] = u["kurulu_mwe"]
    satirlar = []
    for kaynak, k in u.groupby("kaynak_grup"):
        agirlikli = (k["yekf_usd"] * k["agirlik"]).sum() / k["agirlik"].sum()
        yk = k[k["yekf2_usd"].fillna(0) > 0]
        satirlar.append({
            "kaynak_grup": kaynak, "tesis": int(len(k)), "mwe": float(k["kurulu_mwe"].sum()),
            "agirlikli_ort": float(agirlikli), "min": float(k["yekf_usd"].min()), "max": float(k["yekf_usd"].max()),
            "yerli_katkili_tesis": int(len(yk)),
            "yerli_katki_ort": float(yk["yekf2_usd"].mean()) if len(yk) else float("nan"),
        })
    return pd.DataFrame(satirlar).sort_values("mwe", ascending=False).reset_index(drop=True)


def tl_fiyatli(df: pd.DataFrame) -> pd.DataFrame:
    """TL fiyatlı (3453 sayılı Karar) tesisler: kaynak bazında özet (TL kuruş/kWh)."""
    a = ana(df)
    t = a[a["yekf_tl"].notna()]
    g = t.groupby("kaynak_grup").agg(tesis=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum"),
                                    ort=("yekf_tl", "mean"), min=("yekf_tl", "min"), max=("yekf_tl", "max")).reset_index()
    return g.sort_values("mwe", ascending=False).reset_index(drop=True)


def yerli_katki_takvimi(df: pd.DataFrame) -> pd.DataFrame:
    """Yerli katkıdan yararlanma hakkı olan tesisler: son yerli katkı yılı ve kaynak bazında tesis ve MWe."""
    a = ana(df)
    k = a[a["yerli_katki_son_yil"].notna()].copy()
    k["yerli_katki_son_yil"] = k["yerli_katki_son_yil"].astype(int)
    g = k.groupby(["yerli_katki_son_yil", "kaynak_grup"]).agg(tesis=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum")).reset_index()
    return g.sort_values(["yerli_katki_son_yil", "kaynak_grup"]).reset_index(drop=True)


def giris_dagilimi(df: pd.DataFrame) -> pd.DataFrame:
    """İşletmeye giriş yılı ve kaynak bazında tesis ve MWe."""
    a = ana(df)
    k = a[a["giris_yili"].notna()].copy()
    k["giris_yili"] = k["giris_yili"].astype(int)
    g = k.groupby(["giris_yili", "kaynak_grup"]).agg(tesis=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum")).reset_index()
    return g.sort_values(["giris_yili", "kaynak_grup"]).reset_index(drop=True)


def buyuk_firmalar(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    a = ana(df)
    g = (a.groupby("lisans_sahibi")
         .agg(tesis=("kurulu_mwe", "size"), mwe=("kurulu_mwe", "sum"),
              kaynaklar=("kaynak_grup", lambda s: ", ".join(sorted(set(s)))),
              son_yil=("son_yararlanma_yili", "max"))
         .reset_index().sort_values("mwe", ascending=False).head(n).reset_index(drop=True))
    g["lisans_sahibi"] = g["lisans_sahibi"].map(kisa_ad)
    g["pay"] = g["mwe"] / a["kurulu_mwe"].sum()
    return g


def yalniz_yerli_katki(df: pd.DataFrame) -> pd.DataFrame:
    """6/B kapsamında yalnızca yerli katkı ilave fiyatından faydalanacak tesisler."""
    k = df[df["tablo"] != "ana"].copy()
    k["lisans_sahibi"] = k["lisans_sahibi"].map(kisa_ad)
    return k.sort_values("kurulu_mwe", ascending=False)
