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
