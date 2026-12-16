"""Prozodi (konuşmanın müziği) özellikleri: ses şiddeti, perde, konuşma hızı, duraklamalar.

Fikir: duygular sesin sadece yüksekliğinde değil, perdesinde, hızında ve
duraklamalarında da iz bırakır. Örneğin kızgınlık ve sevinç ikisi de yüksek
sesli olabilir; onları ayıran çoğu zaman perde değişkenliği ve hızdır.
Bu modül bu ölçümleri yapar ve okunabilir hale getirir.
Duygu kararını tek başına bu sayılar vermez; model ile birlikte yorumlanır.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .sabitler import ORNEKLEME_HIZI, TURKCE_UNLULER


@dataclass
class Prozodi:
    sure_sn: float
    siddet_db: float          # Ortalama ses şiddeti (dBFS, 0'a yakın = yüksek ses)
    siddet_degiskenlik_db: float
    perde_hz: float | None    # Ortalama temel frekans (sesin inceliği/kalınlığı)
    perde_degiskenlik_st: float | None  # Perde oynaklığı (yarım ton)
    perde_aralik_st: float | None       # En alçak-en yüksek perde farkı (yarım ton)
    seslilik_orani: float     # Karelerin ne kadarında ses telleri titriyor
    hece_hizi: float | None   # Saniyedeki hece (metin varsa Türkçe ünlülerden, yoksa tahmini)
    duraklama_sayisi: int
    duraklama_orani: float    # Sessizlik süresi / toplam süre

    def sozluk(self) -> dict:
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in asdict(self).items()}


def hece_say(metin: str) -> int:
    """Türkçede hece sayısı ünlü sayısına eşittir."""
    return sum(1 for h in metin if h in TURKCE_UNLULER)


def _sessizlik_araliklari(ses: np.ndarray, sr: int, esik_db: float = 35.0, min_sure: float = 0.25):
    import librosa

    if len(ses) == 0:
        return []
    sesli = librosa.effects.split(ses, top_db=esik_db, frame_length=1024, hop_length=256)
    araliklar = []
    # Sesli parçalar arasındaki boşluklar = duraklamalar
    for i in range(1, len(sesli)):
        bosluk = (sesli[i][0] - sesli[i - 1][1]) / sr
        if bosluk >= min_sure:
            araliklar.append(bosluk)
    return araliklar


def _tahmini_hece_hizi(ses: np.ndarray, sr: int) -> float | None:
    """Metin yoksa: ses zarfındaki tepe sayısından kaba hece hızı tahmini."""
    import librosa
    from scipy.signal import find_peaks

    if len(ses) < sr * 0.5:
        return None
    hop = 160  # 10 ms
    rms = librosa.feature.rms(y=ses, frame_length=400, hop_length=hop)[0]
    if rms.max() <= 0:
        return None
    # Desibel ölçeğinde çalış: yüksek ve alçak heceler eşit sayılsın (son 40 dB → 0..1).
    db = 20 * np.log10(np.maximum(rms, 1e-6))
    zarf = np.clip((db - (db.max() - 40)) / 40, 0, 1)
    zarf = np.convolve(zarf, np.ones(3) / 3, mode="same")
    tepeler, _ = find_peaks(zarf, height=0.35, distance=int(0.1 * sr / hop), prominence=0.12)
    return len(tepeler) / (len(ses) / sr)


def prozodi_cikar(ses: np.ndarray, sr: int = ORNEKLEME_HIZI, metin: str | None = None,
                  perde_hesapla: bool = True) -> Prozodi:
    import librosa

    sure = len(ses) / sr
    if sure == 0:
        return Prozodi(0.0, -100.0, 0.0, None, None, None, 0.0, None, 0, 0.0)

    rms = librosa.feature.rms(y=ses, frame_length=1024, hop_length=256)[0]
    db = 20 * np.log10(np.maximum(rms, 1e-6))
    aktif = db > (db.max() - 40)  # sessiz kareleri ortalamaya katma
    siddet = float(db[aktif].mean()) if aktif.any() else float(db.mean())
    siddet_std = float(db[aktif].std()) if aktif.any() else 0.0

    perde = perde_std = perde_aralik = None
    seslilik = 0.0
    if perde_hesapla and sure >= 0.3:
        f0, sesli, _ = librosa.pyin(ses, fmin=65, fmax=500, sr=sr, frame_length=1024, hop_length=256)
        f0 = f0[~np.isnan(f0)]
        seslilik = float(np.mean(sesli)) if len(sesli) else 0.0
        if len(f0) >= 5:
            perde = float(np.median(f0))
            yarim_ton = 12 * np.log2(f0 / perde)
            perde_std = float(np.std(yarim_ton))
            perde_aralik = float(np.percentile(yarim_ton, 95) - np.percentile(yarim_ton, 5))

    duraklamalar = _sessizlik_araliklari(ses, sr)
    if metin:
        konusma_suresi = max(sure - sum(duraklamalar), 0.1)
        hece_hizi = hece_say(metin) / konusma_suresi
    else:
        hece_hizi = _tahmini_hece_hizi(ses, sr)

    return Prozodi(
        sure_sn=sure,
        siddet_db=siddet,
        siddet_degiskenlik_db=siddet_std,
        perde_hz=perde,
        perde_degiskenlik_st=perde_std,
        perde_aralik_st=perde_aralik,
        seslilik_orani=seslilik,
        hece_hizi=hece_hizi,
        duraklama_sayisi=len(duraklamalar),
        duraklama_orani=float(sum(duraklamalar) / sure),
    )


def goreli_yorum(p: Prozodi, ortalama: dict) -> str:
    """Bir parçayı aynı kaydın ortalamasıyla karşılaştırıp kısa Türkçe yorum üretir.

    Kişiden kişiye ses farklı olduğu için mutlak değil, konuşmacının kendi
    ortalamasına göre yorum yapılır.
    """
    notlar = []
    if p.siddet_db - ortalama.get("siddet_db", p.siddet_db) > 3:
        notlar.append("sesi yükselmiş")
    elif ortalama.get("siddet_db", p.siddet_db) - p.siddet_db > 3:
        notlar.append("sesi alçalmış")
    if p.perde_hz and ortalama.get("perde_hz"):
        fark = 12 * np.log2(p.perde_hz / ortalama["perde_hz"])
        if fark > 1.5:
            notlar.append("perdesi incelmiş")
        elif fark < -1.5:
            notlar.append("perdesi kalınlaşmış")
    if p.perde_degiskenlik_st is not None and ortalama.get("perde_degiskenlik_st"):
        if p.perde_degiskenlik_st > 1.4 * ortalama["perde_degiskenlik_st"]:
            notlar.append("tonlaması hareketli")
        elif p.perde_degiskenlik_st < 0.7 * ortalama["perde_degiskenlik_st"]:
            notlar.append("tonlaması düz")
    if p.hece_hizi and ortalama.get("hece_hizi"):
        if p.hece_hizi > 1.2 * ortalama["hece_hizi"]:
            notlar.append("hızlı konuşuyor")
        elif p.hece_hizi < 0.8 * ortalama["hece_hizi"]:
            notlar.append("yavaş konuşuyor")
    if p.duraklama_orani > 0.25:
        notlar.append("sık duraklıyor")
    return ", ".join(notlar) if notlar else "konuşmacının olağan tonu"


def ortalama_al(liste: list[Prozodi]) -> dict:
    alanlar = ["siddet_db", "perde_hz", "perde_degiskenlik_st", "hece_hizi"]
    sonuc = {}
    for alan in alanlar:
        degerler = [getattr(p, alan) for p in liste if getattr(p, alan) is not None]
        if degerler:
            sonuc[alan] = float(np.mean(degerler))
    return sonuc


def ozellik_vektoru(ses: np.ndarray, sr: int = ORNEKLEME_HIZI) -> np.ndarray:
    """Klasik makine öğrenmesi için sabit uzunlukta özellik vektörü (prozodi + MFCC istatistikleri).

    'prozodi' eğitim yöntemi bunu kullanır: büyük model indirmeden, CPU'da saniyeler içinde eğitilir.
    """
    import librosa

    p = prozodi_cikar(ses, sr)
    temel = [
        p.siddet_db, p.siddet_degiskenlik_db,
        p.perde_hz or 0.0, p.perde_degiskenlik_st or 0.0, p.perde_aralik_st or 0.0,
        p.seslilik_orani, p.hece_hizi or 0.0, p.duraklama_orani,
    ]
    mfcc = librosa.feature.mfcc(y=ses, sr=sr, n_mfcc=20)
    delta = librosa.feature.delta(mfcc) if mfcc.shape[1] >= 9 else np.zeros_like(mfcc)
    spektral = [
        float(np.mean(librosa.feature.spectral_centroid(y=ses, sr=sr))),
        float(np.mean(librosa.feature.zero_crossing_rate(ses))),
    ]
    return np.concatenate([
        np.array(temel, dtype=np.float32),
        mfcc.mean(axis=1), mfcc.std(axis=1), delta.std(axis=1),
        np.array(spektral, dtype=np.float32),
    ]).astype(np.float32)
