"""Duygu modeli eğitimi.

İki yöntem:
- prozodi:  Ses özelliklerinden (şiddet, perde, hız, duraklama, MFCC) hafif bir model.
            Dakikalar değil saniyeler sürer, GPU istemez. Taban çizgisi olarak iyidir.
- ince-ayar: Önceden eğitilmiş büyük bir konuşma modelinin (wav2vec2 / HuBERT / Whisper
            kodlayıcı) üstüne duygu sınıflandırıcı katman eklenip Türkçe veriyle ince
            ayar yapılır. Sıfırdan model eğitmek değildir: model konuşmayı zaten "duyabiliyor",
            biz ona Türkçe duyguları ayırt etmeyi öğretiyoruz. En iyi sonuç bununla alınır.
"""

from __future__ import annotations

import json
import random
import time
from pathlib import Path

import numpy as np

from .sabitler import ORNEKLEME_HIZI, VARSAYILAN_TEMEL_MODEL
from .ses import ses_yukle
from .veri import bol, manifest_oku, ozet


def _metrikler(gercek: list[int], tahmin: list[int], etiketler: list[str]) -> dict:
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

    return {
        "dogruluk": round(float(accuracy_score(gercek, tahmin)), 4),
        "makro_f1": round(float(f1_score(gercek, tahmin, average="macro", zero_division=0)), 4),
        "rapor": classification_report(gercek, tahmin, labels=list(range(len(etiketler))),
                                       target_names=etiketler, zero_division=0, output_dict=True),
        "karisiklik_matrisi": confusion_matrix(gercek, tahmin, labels=list(range(len(etiketler)))).tolist(),
    }


def _sonuc_yaz(cikti: Path, bilgi: dict) -> None:
    (cikti / "sonuclar.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nTest doğruluğu: %{bilgi['test']['dogruluk'] * 100:.1f}  |  makro F1: {bilgi['test']['makro_f1']:.3f}")
    print(f"Ayrıntılar: {cikti / 'sonuclar.json'}")


# ---------------------------------------------------------------- prozodi yöntemi

def prozodi_egit(csv_yolu: str, cikti: str, test_orani: float = 0.2, tohum: int = 42) -> dict:
    import joblib
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from .prozodi import ozellik_vektoru

    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    ornekler = manifest_oku(csv_yolu)
    etiketler = sorted({o.duygu for o in ornekler})
    egitim, test, bolme = bol(ornekler, test_orani, tohum)
    print(f"Eğitim: {len(egitim)} ({ozet(egitim)})\nTest: {len(test)} ({ozet(test)})\nBölme: {bolme}")

    def ozellikler(liste):
        return np.stack([ozellik_vektoru(ses_yukle(o.dosya)) for o in liste])

    x_e, y_e = ozellikler(egitim), [etiketler.index(o.duygu) for o in egitim]
    x_t, y_t = ozellikler(test), [etiketler.index(o.duygu) for o in test]
    model = make_pipeline(StandardScaler(), RandomForestClassifier(
        n_estimators=300, random_state=tohum, class_weight="balanced", n_jobs=-1))
    model.fit(x_e, y_e)
    bilgi = {
        "yontem": "prozodi",
        "etiketler": etiketler,
        "bolme": bolme,
        "egitim_sayisi": len(egitim),
        "test_sayisi": len(test),
        "test": _metrikler(y_t, list(model.predict(x_t)), etiketler),
    }
    joblib.dump({"model": model, "etiketler": etiketler}, cikti / "prozodi_modeli.joblib")
    _sonuc_yaz(cikti, bilgi)
    print(f"Model: {cikti / 'prozodi_modeli.joblib'}")
    return bilgi


# ---------------------------------------------------------------- ince ayar yöntemi

def _parca_al(ses: np.ndarray, uzunluk: int, rastgele: bool) -> np.ndarray:
    if len(ses) > uzunluk:
        bas = random.randint(0, len(ses) - uzunluk) if rastgele else (len(ses) - uzunluk) // 2
        return ses[bas: bas + uzunluk]
    return ses


def ince_ayar(csv_yolu: str, cikti: str, temel_model: str = VARSAYILAN_TEMEL_MODEL, devir: int = 10,
              grup: int = 8, ogrenme_hizi: float = 3e-5, en_uzun_sn: float = 6.0,
              kodlayiciyi_dondur: bool = False, test_orani: float = 0.2, tohum: int = 42,
              cihaz: str | None = None) -> dict:
    import torch
    from transformers import AutoFeatureExtractor, AutoModelForAudioClassification

    random.seed(tohum)
    np.random.seed(tohum)
    torch.manual_seed(tohum)
    cihaz = cihaz or ("cuda" if torch.cuda.is_available() else "cpu")
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)

    ornekler = manifest_oku(csv_yolu)
    etiketler = sorted({o.duygu for o in ornekler})
    egitim, test, bolme = bol(ornekler, test_orani, tohum)
    egitim, dogrulama, _ = bol(egitim, 0.15, tohum + 1)
    print(f"Eğitim: {len(egitim)} ({ozet(egitim)})\nDoğrulama: {len(dogrulama)}\n"
          f"Test: {len(test)} ({ozet(test)})\nBölme: {bolme}")
    print(f"Temel model: {temel_model}  |  cihaz: {cihaz}")

    cikarici = AutoFeatureExtractor.from_pretrained(temel_model)
    model = AutoModelForAudioClassification.from_pretrained(
        temel_model,
        num_labels=len(etiketler),
        id2label=dict(enumerate(etiketler)),
        label2id={e: i for i, e in enumerate(etiketler)},
        ignore_mismatched_sizes=True,
    ).to(cihaz)

    # Ses dalgasını işleyen ilk evrişim katmanları her zaman dondurulur (az veriyle bozulmasın).
    if hasattr(model, "freeze_feature_encoder"):
        model.freeze_feature_encoder()
    if kodlayiciyi_dondur:  # Sadece en üstteki sınıflandırıcı öğrenir: CPU'da hızlı, daha az doğru.
        for ad, p in model.named_parameters():
            if not any(s in ad for s in ("classifier", "projector")):
                p.requires_grad = False

    uzunluk = int(en_uzun_sn * ORNEKLEME_HIZI)
    print("Sesler okunuyor...")
    e_ses = [ses_yukle(o.dosya) for o in egitim]
    d_ses = [ses_yukle(o.dosya) for o in dogrulama]
    t_ses = [ses_yukle(o.dosya) for o in test]
    e_y = [etiketler.index(o.duygu) for o in egitim]
    d_y = [etiketler.index(o.duygu) for o in dogrulama]
    t_y = [etiketler.index(o.duygu) for o in test]

    # Dengesiz veri için sınıf ağırlıkları
    sayim = np.bincount(e_y, minlength=len(etiketler)).astype(np.float32)
    agirlik = torch.tensor(sayim.sum() / (len(etiketler) * np.maximum(sayim, 1)), device=cihaz)
    kayip_fn = torch.nn.CrossEntropyLoss(weight=agirlik)

    def grup_hazirla(sesler, rastgele):
        parcalar = [_parca_al(s, uzunluk, rastgele) for s in sesler]
        girdi = cikarici(parcalar, sampling_rate=ORNEKLEME_HIZI, padding=True, return_tensors="pt",
                         return_attention_mask=True)
        return {k: v.to(cihaz) for k, v in girdi.items()}

    def degerlendir(sesler, y, mdl=None):
        mdl = mdl or model
        mdl.eval()
        tahminler = []
        with torch.no_grad():
            for i in range(0, len(sesler), grup):
                girdi = grup_hazirla(sesler[i: i + grup], rastgele=False)
                tahminler += mdl(**girdi).logits.argmax(-1).cpu().tolist()
        return _metrikler(y, tahminler, etiketler)

    egitilen = [p for p in model.parameters() if p.requires_grad]
    optim = torch.optim.AdamW(egitilen, lr=ogrenme_hizi, weight_decay=0.01)
    adim_sayisi = devir * ((len(e_ses) + grup - 1) // grup)
    zamanlayici = torch.optim.lr_scheduler.OneCycleLR(optim, max_lr=ogrenme_hizi, total_steps=max(adim_sayisi, 1),
                                                      pct_start=0.1)
    en_iyi, gecmis = -1.0, []
    for d in range(1, devir + 1):
        model.train()
        sira = list(range(len(e_ses)))
        random.shuffle(sira)
        toplam, t0 = 0.0, time.time()
        for i in range(0, len(sira), grup):
            idx = sira[i: i + grup]
            girdi = grup_hazirla([e_ses[j] for j in idx], rastgele=True)
            hedef = torch.tensor([e_y[j] for j in idx], device=cihaz)
            kayip = kayip_fn(model(**girdi).logits, hedef)
            optim.zero_grad()
            kayip.backward()
            torch.nn.utils.clip_grad_norm_(egitilen, 1.0)
            optim.step()
            zamanlayici.step()
            toplam += kayip.item() * len(idx)
        m = degerlendir(d_ses, d_y)
        gecmis.append({"devir": d, "kayip": round(toplam / len(e_ses), 4),
                       "dogrulama_dogruluk": m["dogruluk"], "dogrulama_makro_f1": m["makro_f1"]})
        print(f"Devir {d}/{devir}  kayıp {toplam / len(e_ses):.3f}  doğrulama doğruluk %{m['dogruluk'] * 100:.1f}"
              f"  makro F1 {m['makro_f1']:.3f}  ({time.time() - t0:.0f} sn)")
        if m["makro_f1"] > en_iyi:
            en_iyi = m["makro_f1"]
            model.save_pretrained(cikti)
            cikarici.save_pretrained(cikti)

    # Test kümesi sadece en sonda, bir kez, en iyi modelle ölçülür.
    en_iyi_model = AutoModelForAudioClassification.from_pretrained(cikti).to(cihaz)
    en_iyi_m = degerlendir(t_ses, t_y, en_iyi_model)

    bilgi = {
        "yontem": "ince-ayar",
        "temel_model": temel_model,
        "etiketler": etiketler,
        "bolme": bolme,
        "egitim_sayisi": len(e_ses),
        "dogrulama_sayisi": len(d_ses),
        "test_sayisi": len(t_ses),
        "ayarlar": {"devir": devir, "grup": grup, "ogrenme_hizi": ogrenme_hizi, "en_uzun_sn": en_uzun_sn,
                    "kodlayiciyi_dondur": kodlayiciyi_dondur},
        "gecmis": gecmis,
        "test": en_iyi_m,
        "not": "Doğrulama kümesinde en iyi makro F1'i veren devirdeki model kaydedildi; "
               "test kümesi eğitim sırasında hiç kullanılmadı.",
    }
    _sonuc_yaz(cikti, bilgi)
    print(f"Model klasörü: {cikti}")
    return bilgi
