"""GPU gerektirmeyen eğitim: hazır büyük konuşma modeli + küçük duygu sınıflandırıcısı.

Büyük model (varsayılan XLS-R 300M) değiştirilmez; her klip ondan bir kez geçirilir ve ara
katmanındaki sayılar ("gömme") alınır. Bu sayılardan duyguyu bulan küçük bir sınıflandırıcı
saniyeler içinde eğitilir. İki sınıflandırıcı birlikte kullanılır:

- ham:  klibin gömmesi olduğu gibi
- kişi: konuşmacının kendi ortalaması çıkarılmış gömme (herkesin olağan sesi farklıdır)

Kişi düzeltmesi karışık duygulu kayıtlarda belirgin kazandırır ama kişi bütün kayıtta tek bir
duyguyla konuşuyorsa o duyguyu da siler ve sonuç şans düzeyine iner. Bu yüzden ikisinin ortalaması
alınır; konuşmacının az parçası varsa sadece "ham" kullanılır. Ölçümler: docs/ARASTIRMA.md.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .duygu import DuyguModeli
from .sabitler import ORNEKLEME_HIZI, VARSAYILAN_TEMEL_MODEL

EN_AZ_PARCA = 5      # kişi düzeltmesi için gereken en az parça
KISI_PAYI = 0.5
EN_UZUN_SN = 15.0


class GommeCikarici:
    def __init__(self, temel_model: str, katman: int | None = None, cihaz: str = "cpu"):
        import torch
        from transformers import AutoFeatureExtractor, AutoModel

        self.torch, self.cihaz = torch, cihaz
        self.cikarici = AutoFeatureExtractor.from_pretrained(temel_model)
        model = AutoModel.from_pretrained(temel_model)
        toplam = model.config.num_hidden_layers
        self.katman = katman or max(1, round(toplam * 0.75))
        # Kullanılmayan üst katmanlar hesaplanmasın (son çıktıya ek normalleştirme uygulandığı için bir fazlası kalır).
        model.encoder.layers = model.encoder.layers[: min(self.katman + 1, toplam)]
        self.model = model.to(cihaz).eval()

    def __call__(self, ses: np.ndarray) -> np.ndarray:
        ses = ses[: int(EN_UZUN_SN * ORNEKLEME_HIZI)]
        if len(ses) < ORNEKLEME_HIZI // 4:
            ses = np.pad(ses, (0, ORNEKLEME_HIZI // 4 - len(ses)))
        girdi = self.cikarici(ses, sampling_rate=ORNEKLEME_HIZI, return_tensors="pt")["input_values"].to(self.cihaz)
        with self.torch.inference_mode():
            h = self.model(girdi, output_hidden_states=True).hidden_states[self.katman][0]
        return np.concatenate([h.mean(0).cpu().numpy(), h.std(0).cpu().numpy()])


def _kisi_duzelt(x: np.ndarray, kisiler: np.ndarray) -> np.ndarray:
    x = x.copy()
    for k in np.unique(kisiler):
        x[kisiler == k] -= x[kisiler == k].mean(0)
    return x


def _siniflandirici():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=1000, class_weight="balanced"))


def _egit(x, y, kisiler) -> dict:
    return {"ham": _siniflandirici().fit(x, y), "kisi": _siniflandirici().fit(_kisi_duzelt(x, kisiler), y)}


def _olasilik(m: dict, x: np.ndarray, kisiler: np.ndarray) -> np.ndarray:
    p = m["ham"].predict_proba(x)
    p_kisi = m["kisi"].predict_proba(_kisi_duzelt(x, kisiler))
    for k in np.unique(kisiler):
        sec = kisiler == k
        if sec.sum() >= EN_AZ_PARCA:
            p[sec] = (1 - KISI_PAYI) * p[sec] + KISI_PAYI * p_kisi[sec]
    return p


def gomme_egit(csv_yolu: str, cikti: str, temel_model: str = VARSAYILAN_TEMEL_MODEL, tohum: int = 42,
               cihaz: str | None = None) -> dict:
    """Çapraz doğrulamayla ölçer (her konuşmacı bir kez dışarıda kalır), sonra tüm veriyle son modeli eğitir."""
    import joblib
    import torch
    from sklearn.model_selection import GroupKFold, StratifiedKFold

    from .egitim import _metrikler, _sonuc_yaz
    from .ses import ses_yukle
    from .veri import manifest_oku, ozet

    cihaz = cihaz or ("cuda" if torch.cuda.is_available() else "cpu")
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    ornekler = manifest_oku(csv_yolu)
    etiketler = sorted({o.duygu for o in ornekler})
    y = np.array([etiketler.index(o.duygu) for o in ornekler])
    if len(etiketler) < 2 or np.bincount(y).min() < 2:
        raise ValueError("En az iki duygu ve her duygudan en az iki klip gerekli.")
    print(f"Klipler: {len(ornekler)} ({ozet(ornekler)})\nTemel model: {temel_model}  |  cihaz: {cihaz}")

    cikarici = GommeCikarici(temel_model, cihaz=cihaz)
    x = []
    for i, o in enumerate(ornekler, 1):
        x.append(cikarici(ses_yukle(o.dosya)))
        if i % 100 == 0 or i == len(ornekler):
            print(f"  dinlenen klip: {i}/{len(ornekler)}", flush=True)
    x = np.stack(x)

    gercek_kisi = all(o.konusmaci for o in ornekler)
    kisiler = np.array([o.konusmaci or "?" for o in ornekler])
    n_kisi = len(set(kisiler))
    if gercek_kisi and n_kisi >= 3:
        kat = min(n_kisi, 10)
        bolmeler = GroupKFold(kat).split(x, y, kisiler)
        bolme = f"{kat} katlı, konuşmacıya göre ({n_kisi} kişi; hiçbiri kendi testinde eğitime girmedi)"
    else:
        kat = min(5, int(np.bincount(y).min()))
        bolmeler = StratifiedKFold(kat, shuffle=True, random_state=tohum).split(x, y)
        bolme = f"{kat} katlı, rastgele (yeterli konuşmacı bilgisi yok: sonuç iyimser olabilir)"
    tahmin = np.zeros_like(y)
    for egitim, test in bolmeler:
        m = _egit(x[egitim], y[egitim], kisiler[egitim])
        tahmin[test] = m["ham"].classes_[_olasilik(m, x[test], kisiler[test]).argmax(1)]

    bilgi = {"yontem": "gomme", "temel_model": temel_model, "katman": cikarici.katman, "etiketler": etiketler,
             "bolme": bolme, "egitim_sayisi": len(y), "test_sayisi": len(y),
             "test": _metrikler(y.tolist(), tahmin.tolist(), etiketler),
             "konusmaci_dogrulugu": {str(k): round(float((tahmin == y)[kisiler == k].mean()), 3)
                                     for k in np.unique(kisiler)},
             "not": "Ölçüm çapraz doğrulamayla yapıldı; kaydedilen model verinin tamamıyla eğitildi."}
    yol = cikti / "gomme_modeli.joblib"
    joblib.dump({"tur": "gomme", "temel_model": temel_model, "katman": cikarici.katman, "etiketler": etiketler,
                 "modeller": _egit(x, y, kisiler)}, yol)
    _sonuc_yaz(cikti, bilgi)
    print(f"Model: {yol}")
    return bilgi


class GommeDuyguModeli(DuyguModeli):
    def __init__(self, paket: dict, cihaz: str = "cpu"):
        self.modeller, self.etiketler = paket["modeller"], paket["etiketler"]
        self.cikarici = GommeCikarici(paket["temel_model"], paket["katman"], cihaz)

    def tahmin_toplu(self, sesler, konusmacilar):
        if not len(sesler):
            return []
        p = _olasilik(self.modeller, np.stack([self.cikarici(s) for s in sesler]), np.array(konusmacilar, dtype=str))
        siniflar = self.modeller["ham"].classes_
        return [{self.etiketler[int(s)]: float(o) for s, o in zip(siniflar, satir)} if len(ses) else {}
                for satir, ses in zip(p, sesler)]

    def tahmin(self, ses: np.ndarray) -> dict[str, float]:
        return self.tahmin_toplu([ses], ["?"])[0]
