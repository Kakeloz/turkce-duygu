"""Boru hattını (pipeline) denemek için YAPAY konuşmaya benzer ses üretir.

DİKKAT: Bu sesler gerçek insan konuşması değildir. Sadece kodun uçtan uca çalıştığını
denemek içindir. Bu verideki doğruluk, gerçek Türkçe konuşmadaki başarıyı GÖSTERMEZ.

Her "duygu" için ses şiddeti, perde, perde oynaklığı, hece hızı ve duraklama
değerleri farklı seçilir (gerçek konuşmada gözlenen genel eğilimlere benzer şekilde).

Kullanım:
    python scripts/sentetik_veri_uret.py cikti_klasoru --konusmaci 6 --adet 12
"""

import argparse
import csv
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import lfilter

SR = 16_000

# (şiddet çarpanı, perde çarpanı, perde oynaklığı yarım ton, hece/sn, duraklama olasılığı)
PROFILLER = {
    "kizgin": (1.00, 1.25, 3.5, 5.5, 0.05),
    "mutlu":  (0.85, 1.35, 5.0, 5.0, 0.08),
    "sakin":  (0.40, 1.00, 1.5, 3.8, 0.15),
    "uzgun":  (0.25, 0.88, 0.8, 2.8, 0.35),
}
UNLU_FORMANTLARI = [(730, 1090, 2440), (530, 1840, 2480), (270, 2290, 3010),
                    (570, 840, 2410), (300, 870, 2240), (440, 1020, 2240)]


def formant_filtresi(x, formantlar, sr):
    for f, bw in zip(formantlar, (80, 90, 120)):
        r = np.exp(-np.pi * bw / sr)
        theta = 2 * np.pi * f / sr
        x = lfilter([1 - r], [1, -2 * r * np.cos(theta), r * r], x)
    return x


def hece(f0_dizisi, formant, rng):
    faz = np.cumsum(2 * np.pi * f0_dizisi / SR)
    kaynak = np.sign(np.sin(faz)) * 0.5 + 0.5 * np.sin(faz)  # glottal kaynağa kaba benzetim
    kaynak += 0.02 * rng.standard_normal(len(kaynak))
    ses = formant_filtresi(kaynak, formant, SR)
    zarf = np.hanning(len(ses)) ** 0.6
    return ses * zarf


def cumle(duygu, temel_f0, formant_kaydirma, rng):
    siddet, perde_c, oynaklik, hiz, durak = PROFILLER[duygu]
    hiz *= rng.uniform(0.85, 1.15)
    n_hece = rng.integers(8, 16)
    parcalar = []
    f0_merkez = temel_f0 * perde_c * rng.uniform(0.95, 1.05)
    for i in range(n_hece):
        uzunluk = int(SR / hiz * rng.uniform(0.7, 1.3))
        egim = oynaklik * np.sin(2 * np.pi * rng.uniform(0.2, 1.0) * i / n_hece + rng.uniform(0, 6))
        yt = egim + rng.normal(0, oynaklik / 3) + np.linspace(0, rng.normal(0, oynaklik / 2), uzunluk)
        f0 = f0_merkez * 2 ** (yt / 12)
        formant = [f * formant_kaydirma for f in UNLU_FORMANTLARI[rng.integers(len(UNLU_FORMANTLARI))]]
        parcalar.append(hece(f0, formant, rng))
        bosluk = int(SR * rng.uniform(0.3, 0.7)) if rng.random() < durak else int(SR * 0.02)
        parcalar.append(np.zeros(bosluk))
    ses = np.concatenate([np.zeros(int(0.2 * SR))] + parcalar + [np.zeros(int(0.2 * SR))])
    ses = ses / (np.abs(ses).max() + 1e-9) * 0.9 * siddet * rng.uniform(0.85, 1.15)
    ses += 0.002 * rng.standard_normal(len(ses))  # arka plan gürültüsü
    return ses.astype(np.float32)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cikti")
    p.add_argument("--konusmaci", type=int, default=6)
    p.add_argument("--adet", type=int, default=12, help="Her konuşmacı ve duygu için örnek sayısı")
    p.add_argument("--tohum", type=int, default=0)
    a = p.parse_args()
    rng = np.random.default_rng(a.tohum)
    cikti = Path(a.cikti)
    (cikti / "sesler").mkdir(parents=True, exist_ok=True)
    satirlar = []
    for k in range(a.konusmaci):
        kadin = k % 2 == 0
        temel_f0 = rng.uniform(180, 230) if kadin else rng.uniform(95, 135)
        kaydirma = rng.uniform(1.05, 1.18) if kadin else rng.uniform(0.9, 1.0)
        for duygu in PROFILLER:
            for i in range(a.adet):
                ad = f"sesler/k{k + 1}_{duygu}_{i:03d}.wav"
                sf.write(cikti / ad, cumle(duygu, temel_f0, kaydirma, rng), SR)
                satirlar.append({"dosya": ad, "duygu": duygu, "konusmaci": f"k{k + 1}"})
    with open(cikti / "etiketler.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["dosya", "duygu", "konusmaci"])
        w.writeheader()
        w.writerows(satirlar)
    print(f"{len(satirlar)} yapay ses üretildi: {cikti / 'etiketler.csv'}")


if __name__ == "__main__":
    main()
