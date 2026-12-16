"""Ses dosyası okuma yardımcıları."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .sabitler import ORNEKLEME_HIZI


def ses_yukle(yol: str | Path, sr: int = ORNEKLEME_HIZI) -> np.ndarray:
    """Herhangi bir ses dosyasını (wav, mp3, m4a, ogg...) 16 kHz mono float32 olarak okur."""
    import librosa

    yol = Path(yol)
    if not yol.exists():
        raise FileNotFoundError(f"Ses dosyası bulunamadı: {yol}")
    ses, _ = librosa.load(str(yol), sr=sr, mono=True)
    return ses.astype(np.float32)


def kes(ses: np.ndarray, baslangic: float, bitis: float, sr: int = ORNEKLEME_HIZI) -> np.ndarray:
    """Saniye cinsinden [baslangic, bitis] aralığını keser."""
    a = max(0, int(baslangic * sr))
    b = min(len(ses), int(bitis * sr))
    return ses[a:b]


def sabit_pencereler(sure: float, pencere: float = 4.0, kayma: float | None = None):
    """Metin çıkarılmadan analiz için sesi eşit parçalara böler. (başlangıç, bitiş) listesi döner."""
    kayma = kayma or pencere
    parcalar = []
    t = 0.0
    while t < sure:
        parcalar.append((round(t, 2), round(min(t + pencere, sure), 2)))
        t += kayma
    # Çok kısa son parçayı bir öncekiyle birleştir.
    if len(parcalar) > 1 and parcalar[-1][1] - parcalar[-1][0] < 1.0:
        son = parcalar.pop()
        parcalar[-1] = (parcalar[-1][0], son[1])
    return parcalar
