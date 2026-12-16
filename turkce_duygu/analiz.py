"""Metin + duygu + prozodi analizini birleştiren ana akış."""

from __future__ import annotations

import json
from pathlib import Path

from .duygu import DuyguModeli, ekran_adi, en_olasi
from .prozodi import goreli_yorum, ortalama_al, prozodi_cikar
from .sabitler import ORNEKLEME_HIZI, VARSAYILAN_DIL, VARSAYILAN_WHISPER
from .ses import kes, sabit_pencereler, ses_yukle


def analiz_et(ses_yolu: str | Path, duygu_modeli: str | None, whisper_modeli: str = VARSAYILAN_WHISPER,
              dil: str = VARSAYILAN_DIL, metinsiz: bool = False, pencere_sn: float = 4.0,
              cihaz: str = "cpu", parcalar=None) -> dict:
    """Bir ses dosyasını analiz eder.

    parcalar: dışarıdan zaman damgalı metin parçaları verilirse Whisper çalıştırılmaz
    (testlerde ve başka yazıya dökme araçlarıyla birlikte kullanım için).
    """
    ses = ses_yukle(ses_yolu)
    sure = len(ses) / ORNEKLEME_HIZI

    if parcalar is None:
        if metinsiz:
            parcalar = [(b, s, "") for b, s in sabit_pencereler(sure, pencere_sn)]
        else:
            from .yaziya_dok import yaziya_dok
            parcalar = [(p.baslangic, p.bitis, p.metin)
                        for p in yaziya_dok(ses, whisper_modeli, dil, cihaz=cihaz)]

    model = DuyguModeli.yukle(duygu_modeli, cihaz=cihaz) if duygu_modeli else None

    sonuclar = []
    prozodiler = []
    for bas, bit, metin in parcalar:
        parca_ses = kes(ses, bas, bit)
        p = prozodi_cikar(parca_ses, metin=metin or None)
        prozodiler.append(p)
        kayit = {"baslangic": bas, "bitis": bit, "metin": metin, "prozodi": p.sozluk()}
        if model is not None and len(parca_ses) > 0:
            olas = model.tahmin(parca_ses)
            etiket, guven = en_olasi(olas)
            kayit.update({
                "duygu": etiket,
                "duygu_adi": ekran_adi(etiket),
                "guven": round(guven, 3),
                "olasiliklar": {k: round(v, 3) for k, v in sorted(olas.items(), key=lambda x: -x[1])},
            })
        sonuclar.append(kayit)

    ortalama = ortalama_al(prozodiler)
    for kayit, p in zip(sonuclar, prozodiler):
        kayit["ses_yorumu"] = goreli_yorum(p, ortalama)

    return {
        "dosya": str(ses_yolu),
        "sure_sn": round(sure, 2),
        "dil": dil,
        "duygu_modeli": duygu_modeli,
        "konusmaci_ortalamasi": {k: round(v, 2) for k, v in ortalama.items()},
        "parcalar": sonuclar,
    }


def _sure_yaz(sn: float) -> str:
    return f"{int(sn // 60):02d}:{sn % 60:05.2f}"


def tablo_yaz(sonuc: dict) -> str:
    satirlar = [f"Dosya: {sonuc['dosya']}  ({sonuc['sure_sn']} sn)"]
    if not sonuc["duygu_modeli"]:
        satirlar.append("Not: duygu modeli verilmedi, sadece metin ve ses özellikleri gösteriliyor.")
    satirlar.append("")
    for k in sonuc["parcalar"]:
        bas = f"[{_sure_yaz(k['baslangic'])} - {_sure_yaz(k['bitis'])}]"
        duygu = f" {k['duygu_adi']} (%{k['guven'] * 100:.0f})" if "duygu" in k else ""
        satirlar.append(f"{bas}{duygu}")
        if k["metin"]:
            satirlar.append(f"    \"{k['metin']}\"")
        p = k["prozodi"]
        perde = f"{p['perde_hz']:.0f} Hz" if p["perde_hz"] else "-"
        hiz = f"{p['hece_hizi']:.1f} hece/sn" if p["hece_hizi"] else "-"
        satirlar.append(
            f"    ses: {p['siddet_db']:.1f} dB | perde: {perde} | hız: {hiz} | "
            f"duraklama: {p['duraklama_sayisi']} → {k['ses_yorumu']}"
        )
    return "\n".join(satirlar)


def json_yaz(sonuc: dict, yol: str | Path) -> None:
    Path(yol).write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
