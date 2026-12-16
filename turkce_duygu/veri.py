"""Eğitim verisi okuma.

Veri biçimi: bir CSV dosyası (UTF-8), en az iki sütun:

    dosya,duygu,konusmaci
    sesler/k1_kizgin_001.wav,kizgin,k1
    sesler/k2_mutlu_014.wav,mutlu,k2

- dosya: ses dosyasının yolu (CSV'nin bulunduğu klasöre göre ya da tam yol)
- duygu: etiket (kizgin, sakin, mutlu, uzgun ... İngilizce "angry", "happy" gibi adlar da otomatik çevrilir)
- konusmaci: (isteğe bağlı ama önerilir) konuşmacı kimliği. Verilirse test kümesi
  eğitimde hiç duyulmamış kişilerden seçilir; böylece doğruluk gerçekçi ölçülür.
- metin: (isteğe bağlı) klipte söylenen sözler. `degerlendir` komutu bunu kullanır;
  yoksa ve --whisper verilirse sözler Whisper ile çıkarılır.
"""

from __future__ import annotations

import csv
import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .sabitler import ETIKET_ESLEME


@dataclass
class Ornek:
    dosya: Path
    duygu: str
    konusmaci: str | None
    metin: str | None = None


def manifest_oku(csv_yolu: str | Path) -> list[Ornek]:
    csv_yolu = Path(csv_yolu)
    kok = csv_yolu.parent
    ornekler = []
    with open(csv_yolu, encoding="utf-8-sig", newline="") as f:
        okuyucu = csv.DictReader(f)
        if not okuyucu.fieldnames or "dosya" not in okuyucu.fieldnames or "duygu" not in okuyucu.fieldnames:
            raise ValueError("CSV'de en az 'dosya' ve 'duygu' sütunları olmalı.")
        for satir in okuyucu:
            yol = Path(satir["dosya"])
            if not yol.is_absolute():
                yol = kok / yol
            etiket = satir["duygu"].strip().lower()
            etiket = ETIKET_ESLEME.get(etiket, etiket)
            ornekler.append(Ornek(yol, etiket, (satir.get("konusmaci") or "").strip() or None,
                                  (satir.get("metin") or "").strip() or None))
    eksik = [o.dosya for o in ornekler if not o.dosya.exists()]
    if eksik:
        raise FileNotFoundError(f"{len(eksik)} ses dosyası bulunamadı, ilki: {eksik[0]}")
    return ornekler


def bol(ornekler: list[Ornek], test_orani: float = 0.2, tohum: int = 42):
    """Konuşmacı bilgisi varsa konuşmacıya göre, yoksa duyguya göre dengeli böler."""
    rnd = random.Random(tohum)
    konusmacilar = sorted({o.konusmaci for o in ornekler if o.konusmaci})
    if len(konusmacilar) >= 3 and all(o.konusmaci for o in ornekler):
        rnd.shuffle(konusmacilar)
        n_test = max(1, round(len(konusmacilar) * test_orani))
        test_k = set(konusmacilar[:n_test])
        egitim = [o for o in ornekler if o.konusmaci not in test_k]
        test = [o for o in ornekler if o.konusmaci in test_k]
        return egitim, test, f"konuşmacıya göre (test konuşmacıları: {', '.join(sorted(test_k))})"
    egitim, test = [], []
    gruplar: dict[str, list[Ornek]] = {}
    for o in ornekler:
        gruplar.setdefault(o.duygu, []).append(o)
    for liste in gruplar.values():
        rnd.shuffle(liste)
        n = max(1, round(len(liste) * test_orani))
        test += liste[:n]
        egitim += liste[n:]
    return egitim, test, "rastgele, duyguya göre dengeli (konuşmacı bilgisi yok: sonuç iyimser olabilir)"


def ozet(ornekler: list[Ornek]) -> str:
    sayim = Counter(o.duygu for o in ornekler)
    return ", ".join(f"{k}: {v}" for k, v in sorted(sayim.items()))
