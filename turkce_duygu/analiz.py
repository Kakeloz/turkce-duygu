"""Metin + ses tonu + duygu analizini birleştiren ana akış.

Adımlar:
1. (İsteğe bağlı) Konuşmayı arka plan müziğinden ayır (Demucs).
2. Whisper ile yazıya dök; uzun parçaları kelime zamanlarına göre böl.
3. (İsteğe bağlı) Konuşmacıları ayır (pyannote).
4. Her parça için ses tonunu ölç (şiddet, perde, hız, duraklama) ve konuşmacının kendi
   olağan sesiyle karşılaştırarak "enerji"yi bul.
5. Kelimelerden olumlu/olumsuz ve duygu ipuçlarını çıkar.
6. Varsa hazır ya da eğitilmiş ses duygu modelini çalıştır.
7. Hepsini birleştir (birlestirme.py) ve her karar için kısa bir Türkçe gerekçe yaz.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .birlestirme import (birlestir, cember_olasiliklari, dort_duyguya_indir, enerji_aciklamasi,
                          enerji_hesapla, taban_hesapla)
from .duygu import DuyguModeli, ekran_adi
from .metin_duygu import metin_modeli_yukle
from .prozodi import prozodi_cikar
from .sabitler import ORNEKLEME_HIZI, VARSAYILAN_DIL, VARSAYILAN_WHISPER
from .ses import kes, sabit_pencereler, ses_yukle
from .yaziya_dok import Parca

TEK_KONUSMACI = "konuşmacı"


def _hata_ozeti(hata: Exception) -> str:
    metin = str(hata).strip().splitlines()[0] if str(hata).strip() else ""
    return f"{type(hata).__name__}: {metin[:160]}" if metin else type(hata).__name__


def modelleri_yukle(ses_modeli: str | None = None, metin_modeli: str | None = "sozluk", cihaz: str = "cpu",
                    metinsiz: bool = False) -> tuple[dict, list[str]]:
    """Ses ve metin modellerini bir kez yükler. Yüklenemeyen model atlanır, Türkçe not döner."""
    modeller, notlar = {}, []
    if ses_modeli:
        try:
            modeller["ses"] = DuyguModeli.yukle(ses_modeli, cihaz=cihaz)
        except Exception as hata:  # noqa: BLE001 - eksik model analizi durdurmasın
            notlar.append(f"Ses duygu modeli \"{ses_modeli}\" yüklenemedi ({_hata_ozeti(hata)}); "
                          "ses tonu ölçümleri ve kelimelerle devam edildi.")
    if not metinsiz and metin_modeli and metin_modeli != "yok":
        m = metin_modeli_yukle(metin_modeli, cihaz=cihaz)
        if getattr(m, "uyari", None):
            notlar.append(m.uyari)
        modeller["metin"] = m
    return modeller, notlar


def _parcalari_hazirla(parcalar) -> list[Parca]:
    sonuc = []
    for p in parcalar:
        if isinstance(p, Parca):
            sonuc.append(p)
        else:
            bas, bit, metin, *kalan = p
            sonuc.append(Parca(float(bas), float(bit), metin or "", konusmaci=kalan[0] if kalan else None))
    return sonuc


def analiz_et(ses_yolu: str | Path, ses_modeli: str | None = None, whisper_modeli: str = VARSAYILAN_WHISPER,
              dil: str = VARSAYILAN_DIL, metinsiz: bool = False, pencere_sn: float = 4.0,
              cihaz: str = "cpu", parcalar=None, metin_modeli: str | None = "sozluk",
              vokal_ayir: bool = False, konusmaci_ayir: bool = False, hf_token: str | None = None,
              konusmaci_sayisi: int | None = None, agirliklar: dict | None = None,
              whisper_ipucu: str | None = None, duygu_modeli: str | None = None, ses=None,
              modeller: dict | None = None) -> dict:
    """Bir ses dosyasını analiz eder.

    ses_modeli: ses duygu modeli (eğitilmiş klasör, .joblib, Hugging Face adı ya da
        "turev-hubert" gibi kısa ad). Verilmezse karar ses tonu ölçümleri + kelimelerle verilir.
    metin_modeli: "sozluk" (varsayılan, internetsiz), "sifir-atis", bir Hugging Face adı ya da "yok".
    parcalar: dışarıdan zaman damgalı metin parçaları verilirse Whisper çalıştırılmaz.
    ses: önceden yüklenmiş 16 kHz ses (verilirse dosya okunmaz).
    modeller: önceden yüklenmiş {"ses": ..., "metin": ...} (çok dosya işlerken tekrar yüklememek için).
    """
    ses_modeli = ses_modeli or duygu_modeli  # eski sürümle uyum
    if ses is None:
        ses = ses_yukle(ses_yolu)
    sure = len(ses) / ORNEKLEME_HIZI
    notlar = []
    if sure < 0.3:
        raise ValueError(f"Ses çok kısa ya da boş ({sure:.2f} sn): {ses_yolu}")

    if vokal_ayir:
        try:
            from .ses_ayirma import vokal_ayir as _vokal_ayir

            ses = _vokal_ayir(ses, cihaz=cihaz if cihaz != "cpu" else None)
            notlar.append("Konuşma arka plan müziğinden ayrıldı (Demucs).")
        except Exception as hata:  # noqa: BLE001
            notlar.append(f"Arka plan müziği ayrılamadı ({_hata_ozeti(hata)}); orijinal sesle devam edildi.")

    whisper_kullanildi = False
    if parcalar is not None:
        liste = _parcalari_hazirla(parcalar)
    elif metinsiz:
        liste = [Parca(b, s, "") for b, s in sabit_pencereler(sure, pencere_sn)]
    else:
        try:
            from .yaziya_dok import yaziya_dok

            liste = yaziya_dok(ses, whisper_modeli, dil, cihaz=cihaz, ipucu=whisper_ipucu)
            whisper_kullanildi = True
        except Exception as hata:  # noqa: BLE001 - model indirilemezse en azından ses tonu ölçülsün
            notlar.append(f"Yazıya dökme yapılamadı ({_hata_ozeti(hata)}). Sadece ses tonuna bakıldı; "
                          "internet bağlantısını ya da --whisper model adını kontrol edin.")
            metinsiz = True
            liste = [Parca(b, s, "") for b, s in sabit_pencereler(sure, pencere_sn)]
        if whisper_kullanildi and not liste:
            notlar.append("Kayıtta konuşma bulunamadı; ses tonu eşit parçalarda ölçüldü.")
            liste = [Parca(b, s, "") for b, s in sabit_pencereler(sure, pencere_sn)]

    if konusmaci_ayir and liste:
        try:
            from .konusmaci import konusmaci_ata, konusmacilari_bul

            bolgeler = konusmacilari_bul(ses, token=hf_token, konusmaci_sayisi=konusmaci_sayisi, cihaz=cihaz)
            for p in liste:
                p.konusmaci = konusmaci_ata(p.baslangic, p.bitis, bolgeler)
        except Exception as hata:  # noqa: BLE001
            notlar.append(f"Konuşmacılar ayrılamadı ({_hata_ozeti(hata)}); herkes tek konuşmacı sayıldı.")

    if modeller is None:
        modeller, yukleme_notlari = modelleri_yukle(ses_modeli, metin_modeli, cihaz=cihaz, metinsiz=metinsiz)
        notlar += yukleme_notlari
    model = modeller.get("ses")
    metin_m = None if metinsiz else modeller.get("metin")

    # 1. tur: ölçümler
    olcumler = []
    for p in liste:
        parca_ses = kes(ses, p.baslangic, p.bitis)
        olcumler.append((p, parca_ses, prozodi_cikar(parca_ses, metin=p.metin or None)))

    # Her konuşmacının olağan sesi
    tabanlar = {}
    for k in {p.konusmaci or TEK_KONUSMACI for p, _, _ in olcumler}:
        tabanlar[k] = taban_hesapla([pr for p, _, pr in olcumler if (p.konusmaci or TEK_KONUSMACI) == k])

    ham_sesler = (model.tahmin_toplu([s for _, s, _ in olcumler], [p.konusmaci or TEK_KONUSMACI for p, _, _ in olcumler])
                  if model is not None else [None] * len(olcumler))

    # 2. tur: kararlar
    sonuclar = []
    for (p, _, pr), ham_ses in zip(olcumler, ham_sesler):
        konusmaci = p.konusmaci or TEK_KONUSMACI
        enerji, katkilar = enerji_hesapla(pr, tabanlar[konusmaci])
        metin_s = metin_m.tahmin(p.metin) if (metin_m and p.metin) else None
        degerlik = metin_s.degerlik if metin_s else None

        kaynaklar = {"cember": cember_olasiliklari(enerji, degerlik)}
        if ham_ses:
            kaynaklar["ses_modeli"] = dort_duyguya_indir(ham_ses)
        if metin_s and metin_s.olasiliklar:
            kaynaklar["metin_modeli"] = metin_s.olasiliklar

        kayit = {
            "baslangic": p.baslangic, "bitis": p.bitis, "konusmaci": p.konusmaci, "metin": p.metin,
            "supheli_yazim": p.supheli,
            "prozodi": pr.sozluk(),
            "enerji": None if enerji is None else round(enerji, 3),
            "degerlik": None if degerlik is None else round(degerlik, 3),
            "ses_yorumu": enerji_aciklamasi(enerji, katkilar),
            "kelime_yorumu": metin_s.aciklama if metin_s else "kelimelerde duygu ipucu yok",
            "metin_duygusu": metin_s.etiket if metin_s else None,
        }
        if metin_s and metin_s.ironi:
            kayit["ironi_suphesi"] = True
        if ham_ses:
            kayit["ses_modeli_ham"] = {k: round(v, 3) for k, v in sorted(ham_ses.items(), key=lambda x: -x[1])}

        # Ne model ne kelime ipucu varsa olumlu mu olumsuz mu bilinemez: sadece enerji söylenir.
        yalniz_enerji = model is None and "metin_modeli" not in kaynaklar and degerlik is None
        karar = None if yalniz_enerji else birlestir(kaynaklar, agirliklar)
        if karar:
            kayit.update({
                "duygu": karar.duygu, "duygu_adi": ekran_adi(karar.duygu), "guven": round(karar.guven, 3),
                "olasiliklar": {k: round(v, 3) for k, v in sorted(karar.olasiliklar.items(), key=lambda x: -x[1])},
                "kaynaklar": karar.kaynaklar, "kaynaklar_uyumlu": karar.uyumlu, "belirsiz": karar.belirsiz,
            })
        elif enerji is not None:
            kayit["enerji_tahmini"] = ("enerjik (kızgın ya da mutlu olabilir)" if enerji > 0.15 else
                                       "durgun (üzgün ya da sakin olabilir)" if enerji < -0.15 else
                                       "olağan ton (duygu ipucu yok)")
        sonuclar.append(kayit)

    if model is None and not ses_modeli:
        notlar.append("Ses duygu modeli kullanılmadı: karar ses tonu ölçümleri ve kelimelerle verildi.")
    return {
        "dosya": str(ses_yolu),
        "sure_sn": round(sure, 2),
        "dil": dil,
        "ses_modeli": ses_modeli,
        "metin_modeli": None if metinsiz else metin_modeli,
        "whisper_modeli": whisper_modeli if whisper_kullanildi else None,
        "konusmaci_tabanlari": {k: {a: (round(v, 2) if isinstance(v, float) else v) for a, v in t.__dict__.items()}
                                for k, t in tabanlar.items()},
        "notlar": notlar,
        "parcalar": sonuclar,
        "ozet": ozet_cikar(sonuclar),
    }


def ozet_cikar(parcalar: list[dict]) -> dict:
    """Duyguların konuşma süresine göre payı, konuşmacı başına baskın duygu."""
    sure_duygu: dict[str, float] = {}
    kisi: dict[str, dict[str, float]] = {}
    for p in parcalar:
        if "duygu" not in p:
            continue
        s = p["bitis"] - p["baslangic"]
        sure_duygu[p["duygu"]] = sure_duygu.get(p["duygu"], 0.0) + s
        k = p.get("konusmaci") or TEK_KONUSMACI
        kisi.setdefault(k, {})
        kisi[k][p["duygu"]] = kisi[k].get(p["duygu"], 0.0) + s
    toplam = sum(sure_duygu.values())
    return {
        "duygu_paylari": ({d: round(v / toplam, 3) for d, v in sorted(sure_duygu.items(), key=lambda x: -x[1])}
                          if toplam else {}),
        "konusmaci_baskin_duygu": {k: max(v, key=v.get) for k, v in kisi.items()},
        "belirsiz_parca": sum(1 for p in parcalar if p.get("belirsiz")),
        "celiskili_parca": sum(1 for p in parcalar if p.get("kaynaklar_uyumlu") is False),
    }


def _sure_yaz(sn: float) -> str:
    return f"{int(sn // 60):02d}:{sn % 60:05.2f}"


def tablo_yaz(sonuc: dict) -> str:
    satirlar = [f"Dosya: {sonuc['dosya']}  ({sonuc['sure_sn']} sn)"]
    satirlar += [f"Not: {n}" for n in sonuc.get("notlar", [])]
    satirlar.append("")
    for k in sonuc["parcalar"]:
        bas = f"[{_sure_yaz(k['baslangic'])} - {_sure_yaz(k['bitis'])}]"
        kim = f" {k['konusmaci']}:" if k.get("konusmaci") else ""
        if "duygu" in k:
            ek = ""
            if k.get("belirsiz"):
                ek = "  (emin değilim)"
            elif k.get("kaynaklar_uyumlu") is False:
                ek = "  (ses ve kelimeler farklı şey söylüyor)"
            duygu = f" {k['duygu_adi']} (%{k['guven'] * 100:.0f}){ek}"
        else:
            duygu = f" {k.get('enerji_tahmini', 'ölçülemedi')}"
        satirlar.append(f"{bas}{kim}{duygu}")
        if k["metin"]:
            supheli = "  [yazım şüpheli]" if k.get("supheli_yazim") else ""
            satirlar.append(f"    \"{k['metin']}\"{supheli}")
        neden = f"ses: {k['ses_yorumu']}"
        if k["metin"]:
            neden += f" · kelimeler: {k['kelime_yorumu']}"
        if k.get("kaynaklar", {}).get("ses_modeli"):
            sm = k["kaynaklar"]["ses_modeli"]
            neden += f" · ses modeli: {ekran_adi(max(sm, key=sm.get))}"
        satirlar.append(f"    {neden}")
        p = k["prozodi"]
        perde = f"{p['perde_hz']:.0f} Hz" if p["perde_hz"] else "-"
        hiz = f"{p['hece_hizi']:.1f} hece/sn" if p["hece_hizi"] else "-"
        satirlar.append(f"    ölçüm: {p['siddet_db']:.1f} dB | perde {perde} | hız {hiz} | "
                        f"duraklama {p['duraklama_sayisi']}")
    oz = sonuc.get("ozet", {})
    if oz.get("duygu_paylari"):
        satirlar.append("")
        paylar = ", ".join(f"{ekran_adi(d)} %{v * 100:.0f}" for d, v in oz["duygu_paylari"].items())
        satirlar.append(f"Özet (konuşma süresine göre): {paylar}")
        if len(oz["konusmaci_baskin_duygu"]) > 1:
            satirlar.append("Konuşmacılar: " + ", ".join(
                f"{k} → {ekran_adi(d)}" for k, d in oz["konusmaci_baskin_duygu"].items()))
    return "\n".join(satirlar)


def json_yaz(sonuc: dict, yol: str | Path) -> None:
    Path(yol).write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")


CSV_SUTUNLARI = ["dosya", "baslangic", "bitis", "konusmaci", "metin", "duygu", "duygu_adi", "guven", "belirsiz",
                 "kaynaklar_uyumlu", "metin_duygusu", "ironi_suphesi", "enerji", "degerlik", "enerji_tahmini",
                 "ses_yorumu", "kelime_yorumu", "supheli_yazim"]


def parca_satirlari(sonuc: dict) -> list[dict]:
    """Her parça için düz bir satır (CSV ya da tablo için)."""
    return [{s: (sonuc["dosya"] if s == "dosya" else k.get(s)) for s in CSV_SUTUNLARI} for k in sonuc["parcalar"]]


def csv_yaz(satirlar: list[dict], yol: str | Path, sutunlar: list[str] | None = None) -> None:
    """Excel'in Türkçe harfleri doğru açması için UTF-8 BOM ile yazar."""
    sutunlar = sutunlar or CSV_SUTUNLARI
    with open(yol, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=sutunlar, extrasaction="ignore")
        w.writeheader()
        for r in satirlar:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})
