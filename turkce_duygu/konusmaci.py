"""Konuşmacı ayırma (isteğe bağlı): "kim ne zaman konuştu?"

Neden önemli: araç sesin yüksekliğini ve perdesini her konuşmacının KENDİ olağan sesiyle
karşılaştırır. İki kişinin konuştuğu bir kayıtta kalın sesli biri ile ince sesli biri aynı
ortalamaya katılırsa, ince sesli kişi hep "heyecanlı" görünür. Konuşmacılar ayrılınca her
kişi kendi tabanıyla karşılaştırılır.

pyannote.audio kullanılır (MIT). Model Hugging Face'te "kapılı"dır: kullanmadan önce
https://huggingface.co/pyannote/speaker-diarization-3.1 sayfasında koşulları kendiniz kabul
etmeli ve bir erişim anahtarı (HF token) almalısınız.
Kurulum: pip install "turkce-duygu[konusmaci]"
"""

from __future__ import annotations

import os

import numpy as np

from .sabitler import ORNEKLEME_HIZI

PYANNOTE_MODELI = "pyannote/speaker-diarization-3.1"


def konusmacilari_bul(ses: np.ndarray, sr: int = ORNEKLEME_HIZI, token: str | None = None,
                      konusmaci_sayisi: int | None = None, cihaz: str = "cpu") -> list[tuple[float, float, str]]:
    """(başlangıç, bitiş, konuşmacı) listesi döner."""
    try:
        import torch
        from pyannote.audio import Pipeline
    except ImportError as e:
        raise RuntimeError("Konuşmacı ayırma için pyannote.audio gerekli: pip install pyannote.audio") from e
    token = token or os.environ.get("HF_TOKEN")
    if not token:
        raise RuntimeError("Konuşmacı ayırma için Hugging Face erişim anahtarı gerekli (--hf-token ya da HF_TOKEN).")
    try:
        boru = Pipeline.from_pretrained(PYANNOTE_MODELI, token=token)
    except TypeError:  # eski pyannote sürümleri
        boru = Pipeline.from_pretrained(PYANNOTE_MODELI, use_auth_token=token)
    boru.to(torch.device(cihaz))
    girdi = {"waveform": torch.from_numpy(ses[None, :]), "sample_rate": sr}
    sonuc = boru(girdi, num_speakers=konusmaci_sayisi) if konusmaci_sayisi else boru(girdi)
    ann = getattr(sonuc, "speaker_diarization", sonuc)  # pyannote 4 farklı nesne döner
    return [(float(t.start), float(t.end), str(k)) for t, _, k in ann.itertracks(yield_label=True)]


def konusmaci_ata(baslangic: float, bitis: float, bolgeler: list[tuple[float, float, str]]) -> str | None:
    """Parçayla en çok örtüşen konuşmacıyı döner."""
    ortusme: dict[str, float] = {}
    for b, s, k in bolgeler:
        o = min(bitis, s) - max(baslangic, b)
        if o > 0:
            ortusme[k] = ortusme.get(k, 0.0) + o
    return max(ortusme, key=ortusme.get) if ortusme else None
