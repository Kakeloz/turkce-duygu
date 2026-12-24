"""Hazır ses modellerinin yüklenmesi (internetsiz: aynı yapıda küçük rastgele modellerle)."""

import json

import numpy as np
import pytest


def test_turkce_hubert_yapisindaki_model_yuklenir(tmp_path):
    pytest.importorskip("torch")
    from transformers import HubertConfig, Wav2Vec2FeatureExtractor

    from turkce_duygu.duygu import DuyguModeli, _ozel_model_sinifi

    ayar = HubertConfig(hidden_size=32, num_hidden_layers=2, num_attention_heads=2, intermediate_size=64,
                        conv_dim=(16, 16), conv_kernel=(10, 3), conv_stride=(5, 2), num_conv_pos_embeddings=16,
                        num_conv_pos_embedding_groups=2, id2label={0: "Angry", 1: "Calm", 2: "Happy", 3: "Sad"},
                        label2id={"Angry": 0, "Calm": 1, "Happy": 2, "Sad": 3})
    ayar.pooling_mode = "mean"
    _ozel_model_sinifi("hubert")(ayar).save_pretrained(tmp_path)
    Wav2Vec2FeatureExtractor(feature_size=1, sampling_rate=16000, padding_value=0.0, do_normalize=True,
                             return_attention_mask=True).save_pretrained(tmp_path)
    assert json.loads((tmp_path / "config.json").read_text())["architectures"] == ["HubertForSpeechClassification"]

    model = DuyguModeli.yukle(str(tmp_path))
    assert model.etiketler == ["kizgin", "sakin", "mutlu", "uzgun"]
    olas = model.tahmin(np.random.randn(16000).astype(np.float32))
    assert sum(olas.values()) == pytest.approx(1.0, abs=1e-4)


def test_gomme_egitimi_ve_analizde_kullanimi(tmp_path):
    """Rastgele küçük bir temel modelle: eğitim, kaydetme, yükleme, analiz ve kişi düzeltmesi."""
    pytest.importorskip("torch")
    import soundfile as sf
    from transformers import Wav2Vec2Config, Wav2Vec2FeatureExtractor, Wav2Vec2Model

    from turkce_duygu.analiz import analiz_et
    from turkce_duygu.duygu import DuyguModeli
    from turkce_duygu.gomme import GommeCikarici, gomme_egit

    temel = tmp_path / "temel"
    Wav2Vec2Model(Wav2Vec2Config(
        hidden_size=32, num_hidden_layers=4, num_attention_heads=2, intermediate_size=64, conv_dim=(16, 16),
        conv_kernel=(10, 8), conv_stride=(5, 8), num_conv_pos_embeddings=16, num_conv_pos_embedding_groups=2,
        do_stable_layer_norm=True, feat_extract_norm="layer")).save_pretrained(temel)
    Wav2Vec2FeatureExtractor(feature_size=1, sampling_rate=16000, padding_value=0.0, do_normalize=False).save_pretrained(temel)

    rnd = np.random.default_rng(0)

    def ornek_ses(duygu):  # hışırtı / kalın ton: ayrımı rastgele model bile duyabilir
        if duygu == "kizgin":
            return (0.2 * rnd.standard_normal(16000)).clip(-1, 1).astype(np.float32)
        return (0.3 * np.sin(2 * np.pi * rnd.uniform(120, 160) * np.arange(16000) / 16000)).astype(np.float32)

    satirlar = ["dosya,duygu,konusmaci"]
    for kisi in range(3):
        for i in range(6):
            for duygu in ("kizgin", "uzgun"):
                ad = f"{kisi}_{duygu}_{i}.wav"
                sf.write(tmp_path / ad, ornek_ses(duygu), 16000)
                satirlar.append(f"{ad},{duygu},k{kisi}")
    (tmp_path / "e.csv").write_text("\n".join(satirlar), encoding="utf-8")
    bilgi = gomme_egit(tmp_path / "e.csv", tmp_path / "m", temel_model=str(temel), cihaz="cpu")
    assert bilgi["katman"] == 3 and "3 kişi" in bilgi["bolme"]
    assert bilgi["test"]["dogruluk"] > 0.9

    yol = str(tmp_path / "m" / "gomme_modeli.joblib")
    olas = DuyguModeli.yukle(yol).tahmin(ornek_ses("kizgin"))
    assert max(olas, key=olas.get) == "kizgin" and sum(olas.values()) == pytest.approx(1.0)

    # Üst katmanları atmak seçilen katmanın çıktısını değiştirmemeli
    ses = rnd.standard_normal(16000).astype(np.float32) * 0.1
    import torch
    with torch.inference_mode():
        tam = Wav2Vec2Model.from_pretrained(temel).eval()(torch.tensor(ses)[None], output_hidden_states=True).hidden_states[3][0]
    assert np.allclose(GommeCikarici(str(temel), 3)(ses)[:32], tam.mean(0).numpy(), atol=1e-4)

    sonuc = analiz_et("x", ses=np.concatenate([ses] * 8), metinsiz=True, pencere_sn=1.0, ses_modeli=yol)
    assert len(sonuc["parcalar"]) == 8 and all("duygu" in p for p in sonuc["parcalar"])
