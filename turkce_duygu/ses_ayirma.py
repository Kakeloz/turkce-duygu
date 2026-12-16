"""Konuşmayı arka plandaki müzik ve gürültüden ayırma (Demucs, MIT lisansı).

Dizi, film ve video seslerinde arka plan müziği hem Whisper'ı hem de perde ölçümünü
bozar: müzikteki notalar konuşmanın perdesi sanılır. Demucs sesi "vokal" ve "geri kalan"
olarak ikiye ayırır; analiz sadece vokal kısmı üzerinde yapılır.
Gerçek bir Colab denemesinde (16 Aralık 2026) müzikli bir dizi sahnesinde sesli karelerin
oranı 0.34'ten 0.57'ye çıktı ve perde oynaklığı makul değerlere indi.

Kurulum: pip install "turkce-duygu[ayirma]"  (ya da pip install demucs)
İlk çalıştırmada Demucs modeli (≈ 80 MB) internetten indirilir. GPU ile çok daha hızlıdır;
CPU'da bir dakikalık ses birkaç dakika sürebilir.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from .sabitler import ORNEKLEME_HIZI


def demucs_kurulu_mu() -> bool:
    import importlib.util
    return importlib.util.find_spec("demucs") is not None


def vokal_ayir(ses: np.ndarray, sr: int = ORNEKLEME_HIZI, model: str = "htdemucs",
               cihaz: str | None = None) -> np.ndarray:
    """Sesin sadece konuşma (vokal) kısmını döner. Girdi ve çıktı 16 kHz mono."""
    if not demucs_kurulu_mu():
        raise RuntimeError("Konuşmayı müzikten ayırmak için Demucs gerekli: pip install demucs")
    import librosa
    import soundfile as sf

    with tempfile.TemporaryDirectory() as gecici:
        gecici = Path(gecici)
        girdi = gecici / "girdi.wav"
        sf.write(girdi, ses, sr)
        komut = [sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", model, "-o", str(gecici / "cikti")]
        if cihaz:
            komut += ["-d", cihaz]
        komut.append(str(girdi))
        sonuc = subprocess.run(komut, capture_output=True, text=True)
        if sonuc.returncode != 0:
            raise RuntimeError("Demucs çalışmadı:\n" + (sonuc.stderr or sonuc.stdout)[-2000:])
        vokal = next((gecici / "cikti").rglob("vocals.wav"), None)
        if vokal is None:
            raise RuntimeError("Demucs çıktısında vocals.wav bulunamadı.")
        y, _ = librosa.load(str(vokal), sr=sr, mono=True)
    # Uzunluk ayrılmadan önceki sesle aynı kalsın (zaman damgaları kaymasın)
    if len(y) < len(ses):
        y = np.pad(y, (0, len(ses) - len(y)))
    return y[: len(ses)].astype(np.float32)
