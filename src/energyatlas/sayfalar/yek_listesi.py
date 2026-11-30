"""YEK listesi 2026: YEKDEM çıkış takvimi, kaynak dağılımı, fiyatlar ve firmalar (EPDK Nihai YEK Listesi)."""

import pandas as pd
import streamlit as st

from src.energyatlas import charts, data, ui, yek_analiz as ya

KAYNAK = "Kaynak: EPDK, 2026 Nihai YEK Listesi."
ILK_CIKIS = 2027


def _tam_izgara(t: pd.DataFrame, x: str, deger: str) -> pd.DataFrame:
    """Her x değeri için tüm kaynakları içeren (eksikler 0) uzun tablo; yığılmış grafikte sütun hizası bozulmaz."""
    p = t.pivot_table(index=x, columns="kaynak_grup", values=deger, aggfunc="sum", fill_value=0)
    p = p.reindex(columns=[k for k in ya.KAYNAK_SIRASI if k in p.columns])
    return p.reset_index().melt(id_vars=x, var_name="kaynak_grup", value_name=deger)


def _bicimli(pivot: pd.DataFrame, ondalik: int) -> pd.DataFrame:
    return pivot.map(lambda v: ui.sayi(v, ondalik)) if hasattr(pivot, "map") else pivot.applymap(lambda v: ui.sayi(v, ondalik))


def render() -> None:
    df = data.yek_listesi()
    a = ya.ana(df)
    o = ya.ozet(df)
    cikis = ya.cikis_ozeti(df)
    c27 = cikis[cikis["cikis_yili"] == ILK_CIKIS].iloc[0]
    pivot_mwe = ya.cikis_pivot(df, "mwe")
    pivot_tesis = ya.cikis_pivot(df, "tesis")

    st.caption(
        "EPDK'nın 2026 Nihai YEK Listesi'ndeki YEKDEM'den yararlanan lisanslı yenilenebilir tesisler. Ana liste "
        f"{o['tesis']} tesis içerir; 6/B kapsamında yalnızca yerli katkı fiyatından faydalanan 4 tesis ayrı gösterilir."
    )
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Tesis (ana liste)", ui.sayi(o["tesis"], 0), f"{o['firma']} lisans sahibi", delta_color="off")
    k2.metric("Kurulu güç", f"{ui.sayi(o['mwe'], 0)} MWe", f"{o['kaynak_sayisi']} kaynak türü", delta_color="off")
    k3.metric(f"{ILK_CIKIS}'de YEKDEM'den çıkan", f"{int(c27['tesis'])} tesis", f"{ui.sayi(c27['mwe'], 0)} MWe", delta_color="off")
    ort = float((a["yekf_usd"] * a["kurulu_mwe"]).sum() / a.loc[a["yekf_usd"].notna(), "kurulu_mwe"].sum())
    k4.metric("Ağırlıklı ort. fiyat (USD)", f"{ui.sayi(ort, 2)} cent/kWh", "dolar fiyatlı tesisler", delta_color="off")

    # ------------------------------------------------------------------ 01 vurgu: 2027
    ui.bolum("01", f"{ILK_CIKIS} itibarıyla YEKDEM'den çıkan tesisler",
             "Son yararlanma yılı 2026 olan tesisler, 2027'den itibaren YEKDEM dışında kalır.")
    satir = pivot_mwe.loc[str(ILK_CIKIS)].drop("Toplam")
    adet = pivot_tesis.loc[str(ILK_CIKIS)].drop("Toplam")
    dagilim = " · ".join(f"**{k}** {int(adet[k])} tesis / {ui.sayi(satir[k], 0)} MWe" for k in satir.index if adet[k] > 0)
    dort_yil = cikis[(cikis["cikis_yili"] >= ILK_CIKIS) & (cikis["cikis_yili"] <= ILK_CIKIS + 3)]
    with st.container(border=True):
        st.markdown(
            f"**{ILK_CIKIS} itibarıyla {int(c27['tesis'])} tesis (toplam {ui.sayi(c27['mwe'], 0)} MWe) YEKDEM'den çıkıyor.** "
            f"Bu, ana listedeki kapasitenin %{ui.sayi(c27['pay'] * 100, 1)}'sı. Kaynak dağılımı: {dagilim}."
        )
        st.markdown(
            f"{ILK_CIKIS}–{ILK_CIKIS + 3} arası dört yılda toplam **{int(dort_yil['tesis'].sum())} tesis / "
            f"{ui.sayi(dort_yil['mwe'].sum(), 0)} MWe** (kapasitenin %{ui.sayi(dort_yil['pay'].sum() * 100, 0)}'ı) YEKDEM dışına çıkar. "
            f"En yoğun çıkış yılı {int(cikis.loc[cikis['mwe'].idxmax(), 'cikis_yili'])}: "
            f"{int(cikis.loc[cikis['mwe'].idxmax(), 'tesis'])} tesis, {ui.sayi(cikis['mwe'].max(), 0)} MWe."
        )

    yil_secenekleri = list(range(ILK_CIKIS, int(a["son_yararlanma_yili"].max()) + 2))
    secili = st.selectbox("Çıkış yılı (tesis ve firma listesi için)", yil_secenekleri, index=0, key="yek_cikis_yil")
    firmalar = ya.firma_cikis(df, secili)
    tesisler = ya.tesis_listesi_cikis(df, secili)
    st.markdown(f"**{secili} itibarıyla YEKDEM'den çıkan firmalar:** {len(firmalar)} firma, {len(tesisler)} tesis, "
                f"{ui.sayi(tesisler['kurulu_mwe'].sum(), 0)} MWe")
    st.dataframe(
        firmalar.rename(columns={"lisans_sahibi": "Firma (lisans sahibi)", "tesis": "Tesis", "mwe": "Kurulu güç (MWe)",
                                 "kaynaklar": "Kaynak", "tesisler": "Tesisler"}),
        hide_index=True, use_container_width=True, height=420,
        column_config={"Kurulu güç (MWe)": st.column_config.NumberColumn(format="%.1f")},
    )
    liste = tesisler[["lisans_sahibi", "tesis_adi", "kaynak", "kurulu_mwe", "giris_yili", "son_yararlanma_yili",
                      "yekf_usd", "yekf_tl"]].rename(columns={"giris_yili": "giris_yili"})
    ui.veri_tablosu(liste, f"{secili}'de çıkan tesislerin listesi", "yek_listesi_2026.csv", KAYNAK)

    # ------------------------------------------------------------------ 02 yıl bazlı çıkış takvimi
    ui.bolum("02", "Yıl bazlı çıkış takvimi",
             "Her yıl kaç tesis ve kaç MWe YEKDEM dışına çıkıyor, kaynak bazında. 2032 ve sonrası tek grupta.")
    metrik = ui.segment(["Kapasite (MWe)", "Tesis sayısı"], "yek_cikis_metrik")
    takvim = ya.cikis_takvimi(df)
    deger = "mwe" if metrik.startswith("Kapasite") else "tesis"
    grafik = _tam_izgara(takvim, "cikis", deger)
    st.plotly_chart(charts.yigin_cubuk(grafik, "cikis", "kaynak_grup", deger,
                                       f"YEKDEM'den çıkış: {metrik.lower()}", "MWe" if deger == "mwe" else "Tesis"),
                    use_container_width=True)
    ui.kaynak(KAYNAK + " Çıkış yılı = son yararlanma yılı + 1 (ör. son yararlanma 2026 ise 2027'de çıkış).")

    tablo = cikis.copy()
    tablo["Yıl"] = tablo["cikis"]
    cikis_tablosu = pd.DataFrame({
        "Çıkış yılı": cikis["cikis"],
        "Tesis": cikis["tesis"].map(lambda v: ui.sayi(v, 0)),
        "Kurulu güç (MWe)": cikis["mwe"].map(lambda v: ui.sayi(v, 0)),
        "Pay": cikis["pay"].map(lambda v: f"%{ui.sayi(v * 100, 1)}"),
        "Kümülatif pay": cikis["kumulatif_pay"].map(lambda v: f"%{ui.sayi(v * 100, 1)}"),
    })
    st.dataframe(cikis_tablosu, hide_index=True, use_container_width=True)

    st.markdown("**Çıkış yılı ve kaynak bazında kurulu güç (MWe)**")
    st.dataframe(_bicimli(pivot_mwe, 0), use_container_width=True)
    st.markdown("**Çıkış yılı ve kaynak bazında tesis sayısı**")
    st.dataframe(pivot_tesis, use_container_width=True)

    # ------------------------------------------------------------------ 03 kalan kapasite
    ui.bolum("03", "YEKDEM'den yararlanabilen kapasitenin erimesi",
             "Her yıl, YEKDEM'den hâlâ yararlanabilen tesislerin toplam kurulu gücü.")
    kalan = ya.kalan_kapasite(df)
    st.plotly_chart(charts.cizgi_alan(kalan.assign(yil=kalan["yil"].astype(int)), "yil", "mwe",
                                      "YEKDEM kapsamında kalan kapasite (MWe)", "MWe", "MWe"),
                    use_container_width=True)
    ilk, son27 = kalan.iloc[0], kalan[kalan["yil"] == ILK_CIKIS].iloc[0]
    ui.kaynak(KAYNAK + f" 2026'da {int(ilk['tesis'])} tesis ({ui.sayi(ilk['mwe'], 0)} MWe) yararlanıyor; "
                       f"{ILK_CIKIS}'de {int(son27['tesis'])} tesis ({ui.sayi(son27['mwe'], 0)} MWe).")

    # ------------------------------------------------------------------ 04 kaynak dağılımı
    ui.bolum("04", "Kaynak bazında dağılım", "Tesis sayısı ve kurulu güç, kaynak türüne göre.")
    kaynak_tablo = ya.kaynak_ozeti(df)
    c1, c2 = st.columns([3, 2])
    with c1:
        st.plotly_chart(charts.yatay_deger_cubuk(kaynak_tablo, "kaynak_grup", "mwe", "Kurulu güç (MWe)", "MWe"),
                        use_container_width=True)
    with c2:
        st.dataframe(pd.DataFrame({
            "Kaynak": kaynak_tablo["kaynak_grup"],
            "Tesis": kaynak_tablo["tesis"],
            "MWe": kaynak_tablo["mwe"].map(lambda v: ui.sayi(v, 0)),
            "Pay": kaynak_tablo["pay"].map(lambda v: f"%{ui.sayi(v * 100, 1)}"),
            "Ort. tesis (MWe)": kaynak_tablo["ort_mwe"].map(lambda v: ui.sayi(v, 1)),
        }), hide_index=True, use_container_width=True)
    ui.kaynak(KAYNAK + " Depolamalı güneş tesisi (1 adet) güneşe dahildir.")

    # ------------------------------------------------------------------ 05 fiyatlar
    ui.bolum("05", "Tesis satış fiyatı ve yerli katkı",
             "Listedeki uygulanan toplam fiyat (YEKF) = kaynak bazlı fiyat + yerli katkı ilave fiyatı.")
    fiyat = ya.fiyat_ozeti(df)
    f1, f2 = st.columns([3, 2])
    with f1:
        st.plotly_chart(charts.yatay_deger_cubuk(fiyat, "kaynak_grup", "agirlikli_ort",
                                                 "Kapasite ağırlıklı ortalama fiyat (USD cent/kWh)", "USD cent/kWh"),
                        use_container_width=True)
    with f2:
        st.dataframe(pd.DataFrame({
            "Kaynak": fiyat["kaynak_grup"], "Tesis": fiyat["tesis"],
            "Ort. (cent/kWh)": fiyat["agirlikli_ort"].map(lambda v: ui.sayi(v, 2)),
            "En düşük": fiyat["min"].map(lambda v: ui.sayi(v, 2)),
            "En yüksek": fiyat["max"].map(lambda v: ui.sayi(v, 2)),
            "Yerli katkılı": fiyat["yerli_katkili_tesis"],
            "Ort. yerli katkı": fiyat["yerli_katki_ort"].map(lambda v: "-" if pd.isna(v) else ui.sayi(v, 2)),
        }), hide_index=True, use_container_width=True)
    tl = ya.tl_fiyatli(df)
    toplam_usd = int(fiyat["tesis"].sum())
    st.markdown(
        f"**Dolar fiyatlı {toplam_usd} tesis** (5346 sayılı Kanun cetvelleri) yukarıda gösterilir. "
        f"**TL fiyatlı {int(tl['tesis'].sum())} tesis** (3453 sayılı Karar) ayrıca listelenir:"
    )
    st.dataframe(pd.DataFrame({
        "Kaynak": tl["kaynak_grup"], "Tesis": tl["tesis"], "MWe": tl["mwe"].map(lambda v: ui.sayi(v, 1)),
        "Ort. (kuruş/kWh)": tl["ort"].map(lambda v: ui.sayi(v, 1)),
        "En düşük": tl["min"].map(lambda v: ui.sayi(v, 1)), "En yüksek": tl["max"].map(lambda v: ui.sayi(v, 1)),
    }), hide_index=True, use_container_width=True)
    ui.kaynak(KAYNAK + " Ortalama, kurulu güçle ağırlıklandırılmıştır. 100 cent = 1 USD; 100 kuruş = 1 TL.")

    yk = ya.yerli_katki_takvimi(df)
    yk_toplam = int(yk["tesis"].sum())
    st.markdown(f"**Yerli katkıdan yararlanma hakkı olan {yk_toplam} tesis** için son yararlanma yılı dağılımı (kurulu güç, MWe):")
    st.plotly_chart(charts.yigin_cubuk(_tam_izgara(yk.assign(yerli_katki_son_yil=yk["yerli_katki_son_yil"].astype(str)),
                                                   "yerli_katki_son_yil", "mwe"),
                                       "yerli_katki_son_yil", "kaynak_grup", "mwe",
                                       "Yerli katkıdan son yararlanma yılı", "MWe"),
                    use_container_width=True)

    # ------------------------------------------------------------------ 06 işletmeye giriş
    ui.bolum("06", "İşletmeye giriş yılı", "Tesislerin geçici kabul (işletmeye giriş) yılına göre kurulu güç.")
    giris = ya.giris_dagilimi(df)
    st.plotly_chart(charts.yigin_cubuk(_tam_izgara(giris.assign(giris_yili=giris["giris_yili"].astype(str)),
                                                   "giris_yili", "mwe"),
                                       "giris_yili", "kaynak_grup", "mwe", "İşletmeye giriş yılına göre kurulu güç (MWe)", "MWe"),
                    use_container_width=True)
    ui.kaynak(KAYNAK + " 2020–2021 YEKDEM'e giren tesislerin yoğunlaştığı dönemdir; çıkışlar da bu dalga nedeniyle 2030–2031'de toplanır.")

    # ------------------------------------------------------------------ 07 büyük firmalar
    ui.bolum("07", "En büyük lisans sahipleri", "Kurulu güce göre ilk 10 firma ve YEKDEM'deki son yılı.")
    bf = ya.buyuk_firmalar(df, 10)
    st.dataframe(pd.DataFrame({
        "Firma": bf["lisans_sahibi"], "Tesis": bf["tesis"], "MWe": bf["mwe"].map(lambda v: ui.sayi(v, 1)),
        "Pay": bf["pay"].map(lambda v: f"%{ui.sayi(v * 100, 1)}"), "Kaynak": bf["kaynaklar"],
        "Son yararlanma yılı": bf["son_yil"].astype(int),
    }), hide_index=True, use_container_width=True)

    # ------------------------------------------------------------------ 08 yalnız yerli katkı (6/B)
    ui.bolum("08", "Yalnızca yerli katkı fiyatından faydalanacak tesisler (6/B)",
             "5346 sayılı Kanun 6/B kapsamında; temel YEKDEM süresi dolmuş olabilir.")
    yy = ya.yalniz_yerli_katki(df)
    st.dataframe(pd.DataFrame({
        "Firma": yy["lisans_sahibi"], "Tesis": yy["tesis_adi"], "Kaynak": yy["kaynak"],
        "MWe": yy["kurulu_mwe"].map(lambda v: ui.sayi(v, 1)),
        "YEKDEM son yılı": yy["son_yararlanma_yili"].astype(int),
        "Yerli katkı son yılı": yy["yerli_katki_son_yil"].astype("Int64"),
    }), hide_index=True, use_container_width=True)
    ui.kaynak(KAYNAK + " Bu tesisler ana listedeki toplamlara dahil edilmemiştir.")

    # ------------------------------------------------------------------ 09 veri
    ui.bolum("09", "Veri tablosu", "Ana liste ve 6/B tablosu, tesis bazında.")
    ui.veri_tablosu(df.drop(columns=["giris_tarihi"]), "YEK listesi 2026 (tesis bazında)", "yek_listesi_2026.csv", KAYNAK)
