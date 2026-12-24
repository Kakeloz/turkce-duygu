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

from .sabitler import DUYGU_ADLARI, ETIKET_ESLEME, ORNEKLEME_HIZI, SES_MODELI_KISAYOLLARI


def _turkce_etiket(etiket: str) -> str:
    anahtar = ETIKET_ESLEME.get(str(etiket).lower(), str(etiket).lower())
    return anahtar


class DuyguModeli:
    """Ortak arayüz: tahmin(ses) -> {etiket: olasılık} sözlüğü."""

    def tahmin(self, ses: np.ndarray) -> dict[str, float]:  # pragma: no cover
        raise NotImplementedError

    def tahmin_toplu(self, sesler: list[np.ndarray], konusmacilar: list[str]) -> list[dict[str, float]]:
        """Bir kaydın bütün parçaları birlikte. Konuşmacının olağan sesini kullanan modeller bunu değiştirir."""
        return [self.tahmin(s) if len(s) else {} for s in sesler]

    ad: str = ""

    @staticmethod
    def yukle(yol_veya_ad: str, cihaz: str = "cpu") -> "DuyguModeli":
        """.joblib dosyası, eğitilmiş klasör, Hugging Face adı ya da kısa ad (ör. "turev-hubert")."""
        if str(yol_veya_ad).endswith(".joblib"):
            if not Path(yol_veya_ad).exists():
                raise FileNotFoundError(f"Model dosyası bulunamadı: {yol_veya_ad}")
            import joblib

            paket = joblib.load(yol_veya_ad)
            if paket.get("tur") == "gomme":
                from .gomme import GommeDuyguModeli

                m = GommeDuyguModeli(paket, cihaz=cihaz)
            else:
                m = ProzodiDuyguModeli(yol_veya_ad)
        else:
            m = TransformerDuyguModeli(SES_MODELI_KISAYOLLARI.get(yol_veya_ad, yol_veya_ad), cihaz=cihaz)
        m.ad = str(yol_veya_ad)
        return m


# Bazı topluluk modelleri (ör. Türkçe HuBERT duygu modeli) transformers'ın standart sınıfıyla
# değil, "XForSpeechClassification" adlı kendi sınıflarıyla kaydedilmiş: zaman boyunca ortalama
# alınıp dense → tanh → out_proj katmanlarından geçirilir. Aynı yapıyı burada kuruyoruz ki bu
# modeller başka depo indirmeden yüklenebilsin.
_OZEL_MIMARILER = {"HubertForSpeechClassification": "hubert", "Wav2Vec2ForSpeechClassification": "wav2vec2"}


def _ozel_model_sinifi(tur: str):
    import torch
    from torch import nn
    from transformers import HubertModel, HubertPreTrainedModel, Wav2Vec2Model, Wav2Vec2PreTrainedModel
    from transformers.modeling_outputs import SequenceClassifierOutput

    Ust, Govde = {"hubert": (HubertPreTrainedModel, HubertModel),
                  "wav2vec2": (Wav2Vec2PreTrainedModel, Wav2Vec2Model)}[tur]

    class SiniflandiriciBas(nn.Module):
        def __init__(self, config):
            super().__init__()
            self.dense = nn.Linear(config.hidden_size, config.hidden_size)
            self.dropout = nn.Dropout(getattr(config, "final_dropout", 0.0))
            self.out_proj = nn.Linear(config.hidden_size, config.num_labels)

        def forward(self, x):
            return self.out_proj(self.dropout(torch.tanh(self.dense(self.dropout(x)))))

    class KonusmaSiniflandirici(Ust):
        def __init__(self, config):
            super().__init__(config)
            setattr(self, tur, Govde(config))
            self.classifier = SiniflandiriciBas(config)
            self.post_init()

        def forward(self, input_values, attention_mask=None, **_):
            h = getattr(self, tur)(input_values, attention_mask=attention_mask)[0]
            kip = getattr(self.config, "pooling_mode", "mean")
            h = h.sum(1) if kip == "sum" else h.max(1)[0] if kip == "max" else h.mean(1)
            return SequenceClassifierOutput(logits=self.classifier(h))

    # Kaydedilen config'te özgün mimari adı yazsın (bu adla tekrar tanınır)
    KonusmaSiniflandirici.__name__ = next(a for a, t in _OZEL_MIMARILER.items() if t == tur)
    return KonusmaSiniflandirici


class TransformerDuyguModeli(DuyguModeli):
    def __init__(self, yol_veya_ad: str, cihaz: str = "cpu", en_uzun_sn: float = 30.0):
        import torch
        from transformers import AutoConfig, AutoFeatureExtractor, AutoModelForAudioClassification

        self.torch = torch
        self.cihaz = cihaz
        self.en_uzun = int(en_uzun_sn * ORNEKLEME_HIZI)
        self.cikarici = AutoFeatureExtractor.from_pretrained(yol_veya_ad)
        ayar = AutoConfig.from_pretrained(yol_veya_ad)
        ozel = next((_OZEL_MIMARILER[a] for a in (ayar.architectures or []) if a in _OZEL_MIMARILER), None)
        if ozel:
            model, bilgi = _ozel_model_sinifi(ozel).from_pretrained(yol_veya_ad, output_loading_info=True)
        else:
            model, bilgi = AutoModelForAudioClassification.from_pretrained(yol_veya_ad, output_loading_info=True)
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
