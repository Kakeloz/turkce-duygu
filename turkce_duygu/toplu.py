"""Bir klasördeki tüm ses ve video kayıtlarını tek seferde analiz eder.

Modeller bir kez yüklenir. Bir dosya okunamazsa ya da hata verirse not edilir ve sıradakine
geçilir; iş yarıda kalmaz. Çıktılar:
- <çıktı>/<dosya adı>.json      : her kaydın tüm ayrıntıları
- <çıktı>/parcalar.csv          : tüm kayıtların tüm cümleleri (Excel'de açılır)
- <çıktı>/ozet.csv              : kayıt başına süre, baskın duygu, duygu payları, hata
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from .analiz import analiz_et, csv_yaz, modelleri_yukle, parca_satirlari
from .duygu import ekran_adi
from .ses import DESTEKLENEN_UZANTILAR

OZET_SUTUNLARI = ["dosya", "durum", "sure_sn", "parca_sayisi", "baskin_duygu", "kizgin", "mutlu", "uzgun", "sakin",
                  "emin_olunmayan_parca", "celiskili_parca", "notlar", "hata"]


def dosyalari_bul(klasor: str | Path, alt_klasorler: bool = True) -> list[Path]:
    klasor = Path(klasor)
    if not klasor.is_dir():
        raise NotADirectoryError(f"Klasör bulunamadı: {klasor}")
    desen = klasor.rglob("*") if alt_klasorler else klasor.glob("*")
    return sorted(p for p in desen if p.is_file() and p.suffix.lower() in DESTEKLENEN_UZANTILAR
                  and not p.name.startswith("."))


def toplu_analiz(klasor: str | Path, cikti: str | Path, alt_klasorler: bool = True, ilerleme=print,
                 **secenekler) -> dict:
    """secenekler analiz_et'e aynen geçer (ses_modeli, metin_modeli, whisper_modeli, cihaz, ...)."""
    dosyalar = dosyalari_bul(klasor, alt_klasorler)
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    if not dosyalar:
        raise FileNotFoundError(f"{klasor} içinde ses ya da video dosyası yok "
                                f"(desteklenenler: {', '.join(sorted(DESTEKLENEN_UZANTILAR))}).")

    modeller, yukleme_notlari = modelleri_yukle(secenekler.get("ses_modeli"), secenekler.get("metin_modeli", "sozluk"),
                                                cihaz=secenekler.get("cihaz", "cpu"),
                                                metinsiz=secenekler.get("metinsiz", False))
    for n in yukleme_notlari:
        ilerleme(f"Not: {n}")

    tum_parcalar, ozetler = [], []
    kullanilan_adlar: set[str] = set()
    for sira, yol in enumerate(dosyalar, 1):
        ad = yol.relative_to(klasor).with_suffix("").as_posix().replace("/", "__")
        while ad in kullanilan_adlar:
            ad += "_"
        kullanilan_adlar.add(ad)
        bas = time.time()
        ilerleme(f"[{sira}/{len(dosyalar)}] {yol.name} ...")
        try:
            sonuc = analiz_et(yol, modeller=modeller, **secenekler)
        except Exception as hata:  # noqa: BLE001 - bir dosya bozuksa diğerleri devam etsin
            ilerleme(f"    HATA: {hata}")
            ozetler.append({"dosya": str(yol), "durum": "hata", "hata": str(hata)})
            continue
        sonuc["notlar"] = yukleme_notlari + sonuc["notlar"]
        (cikti / f"{ad}.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
        tum_parcalar += parca_satirlari(sonuc)
        paylar = sonuc["ozet"]["duygu_paylari"]
        ozetler.append({
            "dosya": str(yol), "durum": "tamam", "sure_sn": sonuc["sure_sn"], "parca_sayisi": len(sonuc["parcalar"]),
            "baskin_duygu": ekran_adi(max(paylar, key=paylar.get)) if paylar else "",
            **{d: paylar.get(d, 0.0) for d in ("kizgin", "mutlu", "uzgun", "sakin")},
            "emin_olunmayan_parca": sonuc["ozet"]["belirsiz_parca"],
            "celiskili_parca": sonuc["ozet"]["celiskili_parca"],
            "notlar": " | ".join(sonuc["notlar"]),
        })
        ilerleme(f"    tamam ({time.time() - bas:.0f} sn, {len(sonuc['parcalar'])} parça)")

    csv_yaz(tum_parcalar, cikti / "parcalar.csv")
    csv_yaz(ozetler, cikti / "ozet.csv", OZET_SUTUNLARI)
    basarili = sum(1 for o in ozetler if o["durum"] == "tamam")
    return {"dosya_sayisi": len(dosyalar), "basarili": basarili, "hatali": len(dosyalar) - basarili,
            "cikti": str(cikti)}
