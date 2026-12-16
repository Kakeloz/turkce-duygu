"""İnternetten model indirmeden, ince ayar kodunu denemek için KÜÇÜK ve RASTGELE bir wav2vec2 modeli kurar.

Bu model hiçbir şey öğrenmemiştir (ağırlıkları rastgeledir). Sadece eğitim kodunun
uçtan uca çalıştığını hızlıca denemek içindir. Gerçek eğitimde
`--temel-model facebook/wav2vec2-xls-r-300m` gibi önceden eğitilmiş bir model kullanın.

Kullanım:
    python scripts/kucuk_deneme_modeli.py deneme_temel_model
"""

import sys

from transformers import Wav2Vec2Config, Wav2Vec2FeatureExtractor, Wav2Vec2ForSequenceClassification

klasor = sys.argv[1] if len(sys.argv) > 1 else "deneme_temel_model"
ayar = Wav2Vec2Config(
    hidden_size=64, num_hidden_layers=2, num_attention_heads=2, intermediate_size=128,
    conv_dim=(32, 32, 32, 32, 32, 32, 32), num_conv_pos_embeddings=16, num_conv_pos_embedding_groups=4,
    classifier_proj_size=32,
)
Wav2Vec2ForSequenceClassification(ayar).save_pretrained(klasor)
Wav2Vec2FeatureExtractor(feature_size=1, sampling_rate=16000, padding_value=0.0,
                         do_normalize=True, return_attention_mask=True).save_pretrained(klasor)
print(f"Küçük deneme modeli kaydedildi: {klasor}")
