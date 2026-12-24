"""Etiketli Türkçe kliplerle aracın ne kadar doğru çalıştığını ölçer.

Her kaynağı (sadece ses tonu+kelime çemberi, ses modeli, metin modeli) ve birleşik kararı
ayrı ayrı puanlar. Böylece hangi parçanın işe yaradığı, hangisinin zarar verdiği görülür.
İsteğe bağlı olarak birleştirme ağırlıklarını bu veriye göre arar.

Dikkat: ağırlıkları hangi veriyle ayarladıysanız, başarıyı BAŞKA kişilerin kayıtlarıyla
ölçün. Aynı veriyle hem ayarlayıp hem ölçmek sonucu olduğundan iyi gösterir.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np

from .birlestirme import (DUYGULAR4, birlestir, cember_olasiliklari, dort_duyguya_indir, enerji_hesapla,
                          taban_hesapla)
from .duygu import DuyguModeli
from .metin_duygu import metin_modeli_yukle
from .prozodi import prozodi_cikar
from .sabitler import DORT_DUYGUYA
from .ses import ses_yukle
from .veri import manifest_oku

TEK = "_hepsi_"


def _puanla(gercek: list[str], tahmin: list[str | None]) -> dict:
    """Doğruluk, makro F1 ve kapsama (karar verilen kliplerin oranı)."""
    ciftler = [(g, t) for g, t in zip(gercek, tahmin) if t is not None]
    if not ciftler:
        return {"kapsama": 0.0, "dogruluk": None, "makro_f1": None, "n": 0}
    g, t = zip(*ciftler)
    dogruluk = float(np.mean([a == b for a, b in ciftler]))
    f1ler = []
    for d in DUYGULAR4:
        tp = sum(1 for a, b in ciftler if a == d and b == d)
        fp = sum(1 for a, b in ciftler if a != d and b == d)
        fn = sum(1 for a, b in ciftler if a == d and b != d)
        if tp + fp + fn == 0:
            continue
        f1ler.append(2 * tp / (2 * tp + fp + fn))
    karisiklik = {a: {b: sum(1 for x, y in ciftler if x == a and y == b) for b in DUYGULAR4} for a in DUYGULAR4}
    return {"kapsama": round(len(ciftler) / len(gercek), 3), "dogruluk": round(dogruluk, 3),
            "makro_f1": round(float(np.mean(f1ler)), 3), "n": len(ciftler), "karisiklik": karisiklik}


def _en(olas):
    return max(olas, key=olas.get) if olas else None


def degerlendir(csv_yolu: str | Path, ses_modeli: str | None = None, metin_modeli: str | None = "sozluk",
                whisper_modeli: str | None = None, cihaz: str = "cpu", agirlik_ara: bool = False,
                cikti: str | Path | None = None) -> dict:
    ornekler = [o for o in manifest_oku(csv_yolu) if DORT_DUYGUYA.get(o.duygu) == o.duygu]
    if not ornekler:
        raise ValueError("CSV'de kizgin/sakin/mutlu/uzgun etiketli klip yok.")
    model = DuyguModeli.yukle(ses_modeli, cihaz=cihaz) if ses_modeli else None
    metin_m = metin_modeli_yukle(metin_modeli, cihaz=cihaz)
    whisper = None
    if whisper_modeli:
        from .yaziya_dok import yaziya_dok as whisper

    kayitlar = []
    for o in ornekler:
        ses = ses_yukle(o.dosya)
        metin = o.metin
        if metin is None and whisper is not None:
            metin = " ".join(p.metin for p in whisper(ses, whisper_modeli, cihaz=cihaz))
        kayitlar.append({"o": o, "ses": ses, "metin": metin or "", "pr": prozodi_cikar(ses, metin=metin or None)})

    # Konuşmacı başına olağan ses
    gruplar: dict[str, list] = {}
    for k in kayitlar:
        gruplar.setdefault(k["o"].konusmaci or TEK, []).append(k["pr"])
    tabanlar = {g: taban_hesapla(v) for g, v in gruplar.items()}

    ham_sesler = (model.tahmin_toplu([k["ses"] for k in kayitlar], [k["o"].konusmaci or TEK for k in kayitlar])
                  if model else [None] * len(kayitlar))
    for k, ham_ses in zip(kayitlar, ham_sesler):
        enerji, _ = enerji_hesapla(k["pr"], tabanlar[k["o"].konusmaci or TEK])
        ms = metin_m.tahmin(k["metin"]) if (metin_m and k["metin"]) else None
        k["kaynaklar"] = {
            "cember": cember_olasiliklari(enerji, ms.degerlik if ms else None),
            "metin_modeli": ms.olasiliklar if ms else None,
            "ses_modeli": dort_duyguya_indir(ham_ses) if ham_ses else None,
        }
        k["sadece_enerji"] = model is None and not (ms and (ms.olasiliklar or ms.degerlik is not None))
        del k["ses"]

    gercek = [k["o"].duygu for k in kayitlar]

    def birlesik(agirliklar=None):
        sonuc = []
        for k in kayitlar:
            if k["sadece_enerji"]:
                sonuc.append(None)
                continue
            karar = birlestir(k["kaynaklar"], agirliklar)
            sonuc.append(karar.duygu if karar else None)
        return sonuc

    rapor = {"klip_sayisi": len(kayitlar), "kaynaklar": {}}
    for ad in ("cember", "metin_modeli", "ses_modeli"):
        if any(k["kaynaklar"][ad] for k in kayitlar):
            tahmin = [None if (ad == "cember" and k["sadece_enerji"]) else _en(k["kaynaklar"][ad])
                      for k in kayitlar]
            rapor["kaynaklar"][ad] = _puanla(gercek, tahmin)
    # Enerji tek başına: kızgın+mutlu = enerjik, üzgün+sakin = durgun ayrımı ne kadar doğru?
    enerji_dogru = []
    for k, g in zip(kayitlar, gercek):
        c = k["kaynaklar"]["cember"]
        if c:
            enerjik = (c["kizgin"] + c["mutlu"]) > 0.5
            enerji_dogru.append(enerjik == (g in ("kizgin", "mutlu")))
    if enerji_dogru:
        rapor["enerji_ayrimi_dogrulugu"] = round(float(np.mean(enerji_dogru)), 3)
    rapor["birlesik"] = _puanla(gercek, birlesik())

    # Emin olunan kararlar: araç "emin değilim" demediğinde doğruluk ne?
    kararlar = [None if k["sadece_enerji"] else birlestir(k["kaynaklar"]) for k in kayitlar]
    emin = [k.duygu if (k and not k.belirsiz) else None for k in kararlar]
    rapor["emin_olunan"] = _puanla(gercek, emin)

    # Konuşmacı başına: araç bazı seslerde iyi, bazılarında kötü olabilir
    kisiler = sorted({k["o"].konusmaci for k in kayitlar if k["o"].konusmaci})
    if len(kisiler) > 1:
        birlesik_tahmin = birlesik()
        rapor["konusmaci_bazinda"] = {}
        for kisi in kisiler:
            sira = [i for i, k in enumerate(kayitlar) if k["o"].konusmaci == kisi]
            rapor["konusmaci_bazinda"][kisi] = _puanla([gercek[i] for i in sira], [birlesik_tahmin[i] for i in sira])

    if agirlik_ara:
        izgara = [0.0, 0.3, 0.6, 1.0, 1.5]
        en_iyi = None
        for w_ses, w_metin, w_cember in itertools.product(izgara, izgara, izgara):
            if w_ses + w_metin + w_cember == 0:
                continue
            w = {"ses_modeli": w_ses, "metin_modeli": w_metin, "cember": w_cember}
            p = _puanla(gercek, birlesik(w))
            if p["makro_f1"] is not None and (en_iyi is None or p["makro_f1"] > en_iyi[1]["makro_f1"]):
                en_iyi = (w, p)
        if en_iyi:
            rapor["en_iyi_agirliklar"] = {"agirliklar": en_iyi[0], "sonuc": en_iyi[1],
                                          "uyari": "Bu ağırlıkları başka kişilerin kayıtlarıyla doğrulayın."}
    if cikti:
        Path(cikti).write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    return rapor


def rapor_yaz(rapor: dict) -> str:
    adlar = {"cember": "Ses tonu + kelimeler (çember)", "metin_modeli": "Sadece kelimeler",
             "ses_modeli": "Sadece ses modeli"}
    s = [f"Klip sayısı: {rapor['klip_sayisi']}", ""]
    for ad, p in rapor["kaynaklar"].items():
        s.append(_satir(adlar[ad], p))
    s.append(_satir("BİRLEŞİK KARAR", rapor["birlesik"]))
    if "emin_olunan" in rapor:
        s.append(_satir("Sadece emin olduğu kararlar", rapor["emin_olunan"]))
    k = rapor["birlesik"].get("karisiklik")
    if k:
        s.append("\nKarışıklık tablosu (satır: gerçek, sütun: aracın kararı)")
        s.append(" " * 10 + "".join(f"{d:>9s}" for d in DUYGULAR4))
        for g in DUYGULAR4:
            s.append(f"{g:10s}" + "".join(f"{k[g][t]:9d}" for t in DUYGULAR4))
    if rapor.get("konusmaci_bazinda"):
        s.append("\nKonuşmacı başına (birleşik karar):")
        for kisi, p in rapor["konusmaci_bazinda"].items():
            s.append("  " + _satir(kisi, p))
    if "enerji_ayrimi_dogrulugu" in rapor:
        s.append(f"Enerjik/durgun ayrımı (sadece ses tonu): %{rapor['enerji_ayrimi_dogrulugu'] * 100:.1f}")
    if "en_iyi_agirliklar" in rapor:
        e = rapor["en_iyi_agirliklar"]
        s.append(f"\nEn iyi ağırlıklar: {e['agirliklar']} → makro F1 {e['sonuc']['makro_f1']}")
        s.append(e["uyari"])
    s.append("\nŞans düzeyi (4 duygu): %25")
    return "\n".join(s)


def _satir(ad, p):
    if p["dogruluk"] is None:
        return f"{ad:32s} karar veremedi"
    return (f"{ad:32s} doğruluk %{p['dogruluk'] * 100:.1f} | makro F1 {p['makro_f1']:.3f} | "
            f"kapsama %{p['kapsama'] * 100:.0f}")
