"""Uzun kayıtlardan (dizi, film, video) eğitim klibi kesme ve veri denetimi.

`klip-kes` şu biçimde bir liste ister (Excel'de hazırlanabilir):

    video,baslangic,bitis,duygu,konusmaci,metin
    bolum1.mp4,12:05,12:09.5,kızgın,oyuncu1,Bunu nasıl yaparsın!
    bolum1.mp4,1:03:20,1:03:26,üzgün,oyuncu2,

- video: listenin bulunduğu klasöre göre ya da tam yol
- baslangic / bitis: saniye (725.5), dakika:saniye (12:05.5) ya da saat:dakika:saniye (1:03:20)
- konusmaci: konuşan oyuncu; aynı kişiye her zaman aynı adı verin
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

import numpy as np

from .sabitler import ORNEKLEME_HIZI
from .ses import aralik_yukle, ses_yukle
from .veri import csv_satirlari, etiketleri_cevir, manifest_oku

EN_KISA_SN, EN_UZUN_SN = 0.8, 12.0
SESSIZ_DB = -50.0
AZ_KLIP = 50  # duygu başına; kesin bir eşik değil, uyarı için kaba bir sınır


def zaman_oku(metin: str) -> float:
    """"725.5", "12:05,5" ya da "1:03:20" → saniye."""
    temiz = (metin or "").strip().replace(",", ".")
    if not re.fullmatch(r"(\d+:){0,2}\d+(\.\d+)?", temiz):
        raise ValueError(f"zaman anlaşılamadı: \"{metin}\" (örnek: 12:05.5)")
    toplam = 0.0
    for parca in temiz.split(":"):
        toplam = toplam * 60 + float(parca)
    return toplam


def _db(ses: np.ndarray) -> float:
    return float(20 * np.log10(max(float(np.sqrt(np.mean(ses ** 2))), 1e-6))) if len(ses) else -120.0


def _dosya_adi(metin: str) -> str:
    return re.sub(r"[^\w-]+", "_", metin).strip("_") or "kayit"


def klipleri_kes(liste_yolu: str | Path, cikti: str | Path, vokal_ayir: bool = False,
                 cihaz: str | None = None) -> dict:
    """Listedeki aralıkları 16 kHz mono WAV olarak keser ve `etiketler.csv` yazar.

    Sorunlu bir satır işi durdurmaz; satır numarası ve nedeniyle "atlanan" listesine girer.
    """
    import soundfile as sf

    liste_yolu, cikti = Path(liste_yolu), Path(cikti)
    basliklar, satirlar = csv_satirlari(liste_yolu)
    eksik = [b for b in ("video", "baslangic", "bitis", "duygu") if b not in basliklar]
    if eksik:
        raise ValueError(f"Listede şu sütunlar yok: {', '.join(eksik)}")
    etiketler = etiketleri_cevir([s["duygu"] for s in satirlar])
    if vokal_ayir:
        from .ses_ayirma import demucs_kurulu_mu

        if not demucs_kurulu_mu():
            raise ValueError("Müzik ayırmak için Demucs gerekli: pip install demucs")

    klasor = cikti / "klipler"
    klasor.mkdir(parents=True, exist_ok=True)
    yazilan, atlanan = [], []
    for no, (s, duygu) in enumerate(zip(satirlar, etiketler), start=2):
        try:
            bas, bit = zaman_oku(s["baslangic"]), zaman_oku(s["bitis"])
            if bit - bas < EN_KISA_SN:
                raise ValueError(f"aralık çok kısa ya da ters ({bit - bas:.1f} sn)")
            video = Path((s["video"] or "").strip())
            ses = aralik_yukle(video if video.is_absolute() else liste_yolu.parent / video, bas, bit)
            if len(ses) / ORNEKLEME_HIZI < EN_KISA_SN:
                raise ValueError("aralık kaydın sonunu aşıyor")
            if _db(ses) < SESSIZ_DB:
                raise ValueError("bu aralıkta ses yok denecek kadar az")
        except (ValueError, OSError, RuntimeError) as hata:
            atlanan.append(f"satır {no}: {hata}")
            continue
        ad = f"{_dosya_adi(video.stem)}_{no:04d}_{duygu}.wav"
        sf.write(klasor / ad, ses, ORNEKLEME_HIZI)  # tek tek yazılır: bütün klipler bellekte birikmesin
        yazilan.append({"dosya": f"klipler/{ad}", "duygu": duygu, "konusmaci": (s.get("konusmaci") or "").strip(),
                        "metin": (s.get("metin") or "").strip()})
    if vokal_ayir:
        _muzigi_ayikla([cikti / y["dosya"] for y in yazilan], cihaz)
    csv_yolu = cikti / "etiketler.csv"
    with open(csv_yolu, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["dosya", "duygu", "konusmaci", "metin"])
        w.writeheader()
        w.writerows(yazilan)
    return {"yazilan": len(yazilan), "atlanan": atlanan, "csv": str(csv_yolu)}


def _muzigi_ayikla(dosyalar: list[Path], cihaz: str | None, en_uzun_sn: float = 600.0) -> None:
    """Klipleri aralarına sessizlik koyup birleştirir ve Demucs'u klip başına değil, grup başına çalıştırır.

    Demucs her çalıştığında modeli yeniden yükler; yüzlerce kısa klipte asıl süreyi bu alır.
    """
    import soundfile as sf

    from .ses_ayirma import vokal_ayir

    bosluk = np.zeros(ORNEKLEME_HIZI, dtype=np.float32)
    grup: list[tuple[Path, np.ndarray]] = []

    def isle():
        temiz = vokal_ayir(np.concatenate([p for _, s in grup for p in (s, bosluk)]), cihaz=cihaz)
        bas = 0
        for yol, s in grup:
            sf.write(yol, temiz[bas: bas + len(s)], ORNEKLEME_HIZI)
            bas += len(s) + len(bosluk)
        grup.clear()

    for yol in dosyalar:
        grup.append((yol, ses_yukle(yol)))
        if sum(len(s) for _, s in grup) > en_uzun_sn * ORNEKLEME_HIZI:
            isle()
    if grup:
        isle()


def veri_kontrol(csv_yolu: str | Path) -> dict:
    """Etiketli verideki, eğitimi bozacak ya da sonucu yanıltacak sorunları bulur."""
    ornekler = manifest_oku(csv_yolu)
    if not ornekler:
        raise ValueError("CSV'de hiç klip yok.")
    duygular = Counter(o.duygu for o in ornekler)
    kisiler: dict[str, Counter] = {}
    for o in ornekler:
        if o.konusmaci:
            kisiler.setdefault(o.konusmaci, Counter())[o.duygu] += 1

    uyarilar, izler, seviyeler = [], {}, {}
    sure = 0.0
    for o in ornekler:
        ses = ses_yukle(o.dosya)
        sn, db = len(ses) / ORNEKLEME_HIZI, _db(ses)
        sure += sn
        seviyeler.setdefault(o.duygu, []).append(db)
        ad = o.dosya.name
        if sn < EN_KISA_SN:
            uyarilar.append(f"{ad}: çok kısa ({sn:.1f} sn)")
        elif sn > EN_UZUN_SN:
            uyarilar.append(f"{ad}: uzun ({sn:.0f} sn); içinde birden çok duygu olabilir, bölmek daha iyi")
        if db < SESSIZ_DB:
            uyarilar.append(f"{ad}: neredeyse sessiz")
        iz = hash(ses.tobytes())
        if iz in izler:
            uyarilar.append(f"{ad}: {izler[iz]} ile aynı ses (biri testte biri eğitimde olursa sonuç şişer)")
        izler.setdefault(iz, ad)

    if len(duygular) < 2:
        uyarilar.append("Tek duygu var; eğitim için en az iki duygu gerekir.")
    for d, n in sorted(duygular.items()):
        if n < AZ_KLIP:
            uyarilar.append(f"\"{d}\" için sadece {n} klip var; öğrenmesi zor olabilir")
    if max(duygular.values()) > 3 * min(duygular.values()):
        uyarilar.append("Duygular dengesiz: en çok klibi olan duygu, en az olanın 3 katından fazla")
    if any(not o.konusmaci for o in ornekler):
        uyarilar.append("Konuşmacısı yazılmamış klipler var; test, eğitimde duyulan kişilerle yapılır ve sonuç şişer")
    elif len(kisiler) < 3:
        uyarilar.append("3'ten az konuşmacı var; model yeni bir kişide denenemez")
    for d in sorted(duygular):
        soyleyen = [k for k, c in kisiler.items() if c[d]]
        if len(kisiler) > 1 and len(soyleyen) == 1:
            uyarilar.append(f"\"{d}\" sadece \"{soyleyen[0]}\" tarafından söyleniyor; "
                            "model duyguyu değil o kişinin sesini öğrenebilir")
    return {"klip_sayisi": len(ornekler), "sure_dk": round(sure / 60, 1), "duygular": dict(sorted(duygular.items())),
            "konusmacilar": {k: dict(sorted(c.items())) for k, c in sorted(kisiler.items())},
            "ortalama_db": {d: round(float(np.mean(v)), 1) for d, v in sorted(seviyeler.items())},
            "uyarilar": uyarilar}


def kontrol_yaz(r: dict, en_cok: int = 25) -> str:
    s = [f"{r['klip_sayisi']} klip, {r['sure_dk']} dakika, {len(r['konusmacilar'])} konuşmacı",
         "Duygular: " + ", ".join(f"{d} {n} (ort. {r['ortalama_db'][d]} dB)" for d, n in r["duygular"].items())]
    s += [f"  {k}: " + ", ".join(f"{d} {n}" for d, n in c.items()) for k, c in r["konusmacilar"].items()]
    if not r["uyarilar"]:
        return "\n".join(s + ["Sorun bulunmadı."])
    s.append(f"\n{len(r['uyarilar'])} uyarı:")
    s += [f"  - {u}" for u in r["uyarilar"][-en_cok:]]
    if len(r["uyarilar"]) > en_cok:
        s.append(f"  ... ve {len(r['uyarilar']) - en_cok} klip uyarısı daha")
    return "\n".join(s)
