"""Whisper ile konuşmayı yazıya döker (faster-whisper kullanır)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .sabitler import VARSAYILAN_DIL, VARSAYILAN_WHISPER


@dataclass
class Parca:
    baslangic: float
    bitis: float
    metin: str


def yaziya_dok(ses: np.ndarray, model_adi: str = VARSAYILAN_WHISPER, dil: str = VARSAYILAN_DIL,
               cihaz: str = "auto") -> list[Parca]:
    """16 kHz mono sesi Whisper ile yazıya döker ve zaman damgalı parçalar döner.

    İlk çalıştırmada model Hugging Face'ten indirilir (small ≈ 500 MB).
    """
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("faster-whisper kurulu değil: pip install faster-whisper") from e

    hesap = "int8" if cihaz in ("cpu", "auto") else "float16"
    model = WhisperModel(model_adi, device=cihaz, compute_type=hesap)
    parcalar, _bilgi = model.transcribe(
        ses, language=dil, vad_filter=True, beam_size=5,
        vad_parameters={"min_silence_duration_ms": 500},
    )
    return [Parca(round(p.start, 2), round(p.end, 2), p.text.strip()) for p in parcalar]
