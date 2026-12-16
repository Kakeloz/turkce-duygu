"""Sesten duygu tahmini.

İki tür model desteklenir:
1. Transformer modeli (wav2vec2 / HuBERT / Whisper kodlayıcı + sınıflandırıcı katman).
   Bu projenin `egit` komutuyla ince ayarlanmış bir klasör ya da Hugging Face'teki
   uyumlu bir model adı verilebilir. En doğru sonuç bununla alınır.
2. Prozodi modeli (`.joblib` dosyası): ses şiddeti, perde, hız, duraklama ve MFCC
   özelliklerinden duygu tahmin eden hafif model. GPU ve büyük indirme gerektirmez.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .sabitler import DUYGU_ADLARI, ETIKET_ESLEME, ORNEKLEME_HIZI


def _turkce_etiket(etiket: str) -> str:
    anahtar = ETIKET_ESLEME.get(str(etiket).lower(), str(etiket).lower())
    return anahtar


class DuyguModeli:
    """Ortak arayüz: tahmin(ses) -> {etiket: olasılık} sözlüğü."""

    def tahmin(self, ses: np.ndarray) -> dict[str, float]:  # pragma: no cover
        raise NotImplementedError

    @staticmethod
    def yukle(yol_veya_ad: str, cihaz: str = "cpu") -> "DuyguModeli":
        if str(yol_veya_ad).endswith(".joblib"):
            return ProzodiDuyguModeli(yol_veya_ad)
        return TransformerDuyguModeli(yol_veya_ad, cihaz=cihaz)


class TransformerDuyguModeli(DuyguModeli):
    def __init__(self, yol_veya_ad: str, cihaz: str = "cpu", en_uzun_sn: float = 30.0):
        import torch
        from transformers import AutoFeatureExtractor, AutoModelForAudioClassification

        self.torch = torch
        self.cihaz = cihaz
        self.en_uzun = int(en_uzun_sn * ORNEKLEME_HIZI)
        self.cikarici = AutoFeatureExtractor.from_pretrained(yol_veya_ad)
        model, bilgi = AutoModelForAudioClassification.from_pretrained(
            yol_veya_ad, output_loading_info=True
        )
        eksik = [k for k in bilgi.get("missing_keys", []) if "classifier" in k or "projector" in k]
        if eksik:
            raise RuntimeError(
                f"'{yol_veya_ad}' içinde sınıflandırıcı katmanın ağırlıkları yok ({', '.join(eksik[:3])}...). "
                "Bu model büyük olasılıkla bu araçla uyumlu biçimde kaydedilmemiş; sonuçlar rastgele olur. "
                "Kendi modelinizi `turkce-duygu egit` ile eğitip o klasörü kullanın."
            )
        self.model = model.to(cihaz).eval()
        self.etiketler = [_turkce_etiket(model.config.id2label[i]) for i in range(model.config.num_labels)]

    def tahmin(self, ses: np.ndarray) -> dict[str, float]:
        ses = ses[: self.en_uzun]
        if len(ses) < ORNEKLEME_HIZI // 4:  # 0.25 sn'den kısa: anlamlı tahmin yok
            ses = np.pad(ses, (0, ORNEKLEME_HIZI // 4 - len(ses)))
        girdi = self.cikarici(ses, sampling_rate=ORNEKLEME_HIZI, return_tensors="pt")
        girdi = {k: v.to(self.cihaz) for k, v in girdi.items()}
        with self.torch.no_grad():
            olasilik = self.model(**girdi).logits.softmax(-1)[0].cpu().numpy()
        return {e: float(o) for e, o in zip(self.etiketler, olasilik)}


class ProzodiDuyguModeli(DuyguModeli):
    def __init__(self, yol: str):
        import joblib

        if not Path(yol).exists():
            raise FileNotFoundError(f"Model dosyası bulunamadı: {yol}")
        paket = joblib.load(yol)
        self.model = paket["model"]
        self.etiketler = paket["etiketler"]

    def tahmin(self, ses: np.ndarray) -> dict[str, float]:
        from .prozodi import ozellik_vektoru

        x = ozellik_vektoru(ses)[None, :]
        olasilik = self.model.predict_proba(x)[0]
        return {self.etiketler[int(s)]: float(o) for s, o in zip(self.model.classes_, olasilik)}


def en_olasi(olasiliklar: dict[str, float]) -> tuple[str, float]:
    etiket = max(olasiliklar, key=olasiliklar.get)
    return etiket, olasiliklar[etiket]


def ekran_adi(etiket: str) -> str:
    return DUYGU_ADLARI.get(etiket, etiket)
