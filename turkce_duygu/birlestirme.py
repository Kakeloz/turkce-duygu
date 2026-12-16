"""Ses tonu ve kelimelerden gelen ipuçlarını birleştirip tek bir duygu kararı verir.

Yöntem (geç birleştirme / "late fusion"):

1. Ses tonundan "enerji" (uyarılmışlık): parçanın ses şiddeti, perdesi, perde oynaklığı ve
   hızı, aynı konuşmacının kendi ortalamasıyla karşılaştırılır. Herkesin sesi farklı olduğu
   için mutlak değerlere değil, kişinin kendi olağan tonuna bakılır. Kayıtta tek parça
   varsa (karşılaştıracak bir şey yoksa) Türkçe konuşma için kaba genel ölçüler kullanılır.
2. Kelimelerden "değerlik": söylenen sözler olumlu mu olumsuz mu (metin_duygu.py).
3. Bu iki eksen Russell'ın duygu çemberinin 4 çeyreğini verir:
       enerjik + olumsuz = kızgın      enerjik + olumlu = mutlu
       durgun  + olumsuz = üzgün       durgun  + olumlu = sakin
4. Varsa hazır ya da eğitilmiş ses modelinin ve metin modelinin doğrudan duygu tahminleri de
   eklenir. Hepsi ağırlıklı geometrik ortalama ile birleştirilir; tek bir kaynağın "sıfır"
   demesi kararı tek başına yok etmesin diye her olasılığa küçük bir taban eklenir.

Neden böyle: Atmaja ve Akagi (2022, Speech Communication) ve önceki çalışmalar, akustik
özelliklerin enerjiyi, kelimelerin ise olumlu/olumsuz ayrımını daha iyi tahmin ettiğini
gösteriyor. Ayrıntı ve kaynaklar: docs/ARASTIRMA.md.

Bu sayılar (ölçekler, ağırlıklar) elle seçilmiş başlangıç değerleridir; etiketli Türkçe
veriyle `turkce-duygu degerlendir` komutu kullanılarak ayarlanmalıdır.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .prozodi import Prozodi

DUYGULAR4 = ["kizgin", "sakin", "mutlu", "uzgun"]

# Bir ölçümün "belirgin değişim" sayılması için gereken fark (konuşmacının ortalamasına göre).
OLCEKLER = {
    "siddet_db": 4.0,             # 4 dB daha yüksek ses
    "perde_st": 2.0,              # 2 yarım ton daha ince ses
    "perde_degiskenlik": 0.35,    # perde oynaklığında yaklaşık %40 artış (log oranı)
    "hece_hizi": 0.2,             # yaklaşık %20 daha hızlı konuşma (log oranı)
    "duraklama_orani": 0.15,      # duraklama oranında 0.15 artış (enerjiyi düşürür)
}
AGIRLIKLAR = {"siddet_db": 1.0, "perde_st": 0.8, "perde_degiskenlik": 0.7, "hece_hizi": 0.8,
              "duraklama_orani": 0.5}

# Karşılaştıracak başka parça yoksa kullanılan kaba genel ölçüler (Türkçe konuşma için).
# Hece hızı: akıcı Türkçe konuşmada saniyede yaklaşık 5-6 hece. Perde oynaklığı: canlı
# konuşmada 2-4 yarım ton. Bunlar kesin bilimsel eşikler değil, makul başlangıç değerleridir.
GENEL_ORTALAMA = {"hece_hizi": 5.5, "perde_degiskenlik_st": 2.5, "duraklama_orani": 0.15}

# Kaynakların varsayılan ağırlıkları (geometrik ortalamada üs olarak).
VARSAYILAN_AGIRLIK = {"ses_modeli": 1.0, "metin_modeli": 0.6, "cember": 0.8}


@dataclass
class Taban:
    """Bir konuşmacının olağan sesi (parçalarının ortalaması)."""

    siddet_db: float | None = None
    perde_hz: float | None = None
    perde_degiskenlik_st: float | None = None
    hece_hizi: float | None = None
    duraklama_orani: float | None = None
    parca_sayisi: int = 0


def taban_hesapla(prozodiler: list[Prozodi]) -> Taban:
    """Ortanca kullanılır: birkaç aşırı parça (bağırma, fısıltı) ortalamayı bozmasın."""
    gecerli = [p for p in prozodiler if p.sure_sn >= 0.5 and p.siddet_db > -90]

    def ortanca(alan):
        d = [getattr(p, alan) for p in gecerli if getattr(p, alan) is not None]
        return float(np.median(d)) if d else None

    return Taban(ortanca("siddet_db"), ortanca("perde_hz"), ortanca("perde_degiskenlik_st"),
                 ortanca("hece_hizi"), ortanca("duraklama_orani"), len(gecerli))


def _log_oran(a, b):
    if a is None or b is None or a <= 0 or b <= 0:
        return None
    return math.log(a / b)


def enerji_hesapla(p: Prozodi, taban: Taban) -> tuple[float | None, dict]:
    """Uyarılmışlık (enerji) puanı: -1 (çok durgun) ... +1 (çok enerjik).

    Döner: (puan, her ölçümün katkısı). Ölçülecek bir şey yoksa puan None.
    """
    if p.sure_sn < 0.3 or p.siddet_db <= -90:
        return None, {}
    goreli = taban.parca_sayisi >= 3
    z = {}
    if goreli:
        if taban.siddet_db is not None:
            z["siddet_db"] = (p.siddet_db - taban.siddet_db) / OLCEKLER["siddet_db"]
        if p.perde_hz and taban.perde_hz:
            z["perde_st"] = 12 * math.log2(p.perde_hz / taban.perde_hz) / OLCEKLER["perde_st"]
        lo = _log_oran(p.perde_degiskenlik_st, taban.perde_degiskenlik_st)
        if lo is not None:
            z["perde_degiskenlik"] = lo / OLCEKLER["perde_degiskenlik"]
        lo = _log_oran(p.hece_hizi, taban.hece_hizi)
        if lo is not None:
            z["hece_hizi"] = lo / OLCEKLER["hece_hizi"]
        if taban.duraklama_orani is not None:
            z["duraklama_orani"] = -(p.duraklama_orani - taban.duraklama_orani) / OLCEKLER["duraklama_orani"]
    else:
        # Ses şiddeti mikrofona göre çok değiştiği için mutlak karşılaştırmada kullanılmaz.
        lo = _log_oran(p.perde_degiskenlik_st, GENEL_ORTALAMA["perde_degiskenlik_st"])
        if lo is not None:
            z["perde_degiskenlik"] = lo / OLCEKLER["perde_degiskenlik"]
        lo = _log_oran(p.hece_hizi, GENEL_ORTALAMA["hece_hizi"])
        if lo is not None:
            z["hece_hizi"] = lo / OLCEKLER["hece_hizi"]
        z["duraklama_orani"] = -(p.duraklama_orani - GENEL_ORTALAMA["duraklama_orani"]) / OLCEKLER["duraklama_orani"]
    if not z:
        return None, {}
    z = {k: float(np.clip(v, -3, 3)) for k, v in z.items()}
    toplam_agirlik = sum(AGIRLIKLAR[k] for k in z)
    puan = sum(AGIRLIKLAR[k] * v for k, v in z.items()) / toplam_agirlik
    # Mutlak karşılaştırma daha az güvenilir: puanı yumuşat.
    olcek = 1.0 if goreli else 0.6
    return float(np.tanh(puan * olcek)), z


def cember_olasiliklari(enerji: float | None, degerlik: float | None, keskinlik: float = 2.5) -> dict | None:
    """Enerji ve değerlikten 4 çeyreğin olasılıklarını hesaplar.

    Bilinmeyen eksen 0.5/0.5 sayılır (ör. metin yoksa olumlu mu olumsuz mu bilinmez).
    """
    if enerji is None and degerlik is None:
        return None
    e = 0.5 if enerji is None else 1 / (1 + math.exp(-keskinlik * enerji))
    d = 0.5 if degerlik is None else 1 / (1 + math.exp(-keskinlik * degerlik))
    return {"kizgin": e * (1 - d), "mutlu": e * d, "uzgun": (1 - e) * (1 - d), "sakin": (1 - e) * d}


def dort_duyguya_indir(olas: dict[str, float]) -> dict[str, float]:
    """Herhangi bir etiket kümesini 4 temel duyguya indirger (bkz. sabitler.DORT_DUYGUYA)."""
    from .sabitler import DORT_DUYGUYA

    dort = {d: 0.0 for d in DUYGULAR4}
    for e, p in olas.items():
        if e in DORT_DUYGUYA:
            dort[DORT_DUYGUYA[e]] += p
    t = sum(dort.values())
    if t <= 0:
        return {d: 0.25 for d in DUYGULAR4}
    return {d: v / t for d, v in dort.items()}


@dataclass
class Karar:
    duygu: str
    guven: float
    olasiliklar: dict[str, float]
    kaynaklar: dict[str, dict] = field(default_factory=dict)  # her kaynağın kendi tahmini
    uyumlu: bool = True        # kaynaklar aynı duyguyu mu gösteriyor
    belirsiz: bool = False     # güven düşük mü


def birlestir(kaynaklar: dict[str, dict | None], agirliklar: dict[str, float] | None = None,
              taban_olasilik: float = 0.03, belirsizlik_esigi: float = 0.4) -> Karar | None:
    """Ağırlıklı geometrik ortalama (log-doğrusal havuzlama) ile birleştirir."""
    agirliklar = {**VARSAYILAN_AGIRLIK, **(agirliklar or {})}
    gecerli = {k: v for k, v in kaynaklar.items() if v}
    if not gecerli:
        return None
    log = np.zeros(len(DUYGULAR4))
    for ad, olas in gecerli.items():
        w = agirliklar.get(ad, 1.0)
        p = np.array([olas.get(d, 0.0) for d in DUYGULAR4]) + taban_olasilik
        log += w * np.log(p / p.sum())
    son = np.exp(log - log.max())
    son /= son.sum()
    olasiliklar = {d: float(v) for d, v in zip(DUYGULAR4, son)}
    duygu = max(olasiliklar, key=olasiliklar.get)
    tercihler = {max(v, key=v.get) for v in gecerli.values()}
    return Karar(
        duygu=duygu,
        guven=olasiliklar[duygu],
        olasiliklar=olasiliklar,
        kaynaklar={k: {d: round(float(p), 3) for d, p in v.items()} for k, v in gecerli.items()},
        uyumlu=len(tercihler) == 1,
        belirsiz=olasiliklar[duygu] < belirsizlik_esigi,
    )


_OLCUM_ADLARI = {
    "siddet_db": ("sesi yükselmiş", "sesi alçalmış"),
    "perde_st": ("perdesi incelmiş", "perdesi kalınlaşmış"),
    "perde_degiskenlik": ("tonlaması hareketli", "tonlaması düz"),
    "hece_hizi": ("hızlı konuşuyor", "yavaş konuşuyor"),
    "duraklama_orani": ("az duraklıyor", "sık duraklıyor"),
}


def enerji_aciklamasi(enerji: float | None, katkilar: dict) -> str:
    if enerji is None:
        return "ses ölçülemedi"
    notlar = []
    for k, v in sorted(katkilar.items(), key=lambda x: -abs(x[1])):
        if abs(v) >= 0.75:
            notlar.append(_OLCUM_ADLARI[k][0 if v > 0 else 1])
    seviye = ("çok enerjik" if enerji > 0.5 else "enerjik" if enerji > 0.15 else
              "çok durgun" if enerji < -0.5 else "durgun" if enerji < -0.15 else "olağan")
    return seviye + (f" ({', '.join(notlar[:3])})" if notlar else "")


def degerlik_aciklamasi(degerlik: float | None, ipuclari: list[str]) -> str:
    if degerlik is None:
        return "kelimelerde duygu ipucu yok"
    seviye = ("olumlu" if degerlik > 0.15 else "olumsuz" if degerlik < -0.15 else "nötr")
    if ipuclari:
        return f"{seviye} ({', '.join(chr(34) + i + chr(34) for i in ipuclari[:3])})"
    return seviye
