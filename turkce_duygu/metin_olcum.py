"""Metinden duygu tanımayı örnek cümlelerle ölçer ve okunur bir rapor yazar.

CSV biçimi: cumle,beklenen[,tur]
beklenen: kizgin, mutlu, uzgun, sakin, olumlu (mutlu ya da sakin), olumsuz (kızgın ya da üzgün),
          yok (duygu ipucu beklenmiyor).
Bir cümlede "olumsuz" bekleniyorsa ve araç "kızgın" ya da "üzgün" derse doğru sayılır.
"mutlu" bekleniyorsa ve araç sadece "olumlu" derse yanlış sayılır (daha az bilgi verdi).
"""

from __future__ import annotations

import csv
from pathlib import Path

from .sabitler import DUYGU_ADLARI

GRUPLAR = {"olumsuz": {"kizgin", "uzgun", "olumsuz"}, "olumlu": {"mutlu", "sakin", "olumlu"},
           "yok": {"yok", "notr"}, "notr": {"yok", "notr"}}
ETIKET_ADLARI = {**DUYGU_ADLARI, "olumlu": "olumlu", "olumsuz": "olumsuz", "notr": "nötr",
                 "yok": "duygu yok"}


def etiket_adi(etiket: str) -> str:
    return ETIKET_ADLARI.get(etiket, etiket)


def dogru_mu(beklenen: str, tahmin: str) -> bool:
    return tahmin == beklenen or tahmin in GRUPLAR.get(beklenen, set())


def cumleleri_oku(yol: str | Path) -> list[dict]:
    with open(yol, encoding="utf-8-sig", newline="") as f:
        satirlar = list(csv.DictReader(f))
    if not satirlar or "cumle" not in satirlar[0] or "beklenen" not in satirlar[0]:
        raise ValueError(f"{yol}: CSV'de 'cumle' ve 'beklenen' sütunları olmalı.")
    return satirlar


def olc(model, satirlar: list[dict]) -> dict:
    """Her cümleyi analiz eder; satır sonuçlarını, doğruluğu ve türe göre doğruluğu döner."""
    sonuclar = []
    for r in satirlar:
        s = model.tahmin(r["cumle"])
        sonuclar.append({"cumle": r["cumle"], "beklenen": r["beklenen"], "tur": r.get("tur", ""),
                         "tahmin": s.etiket, "aciklama": s.aciklama, "ironi": s.ironi,
                         "dogru": dogru_mu(r["beklenen"], s.etiket)})
    turler: dict[str, list[bool]] = {}
    for x in sonuclar:
        turler.setdefault(x["tur"] or "-", []).append(x["dogru"])
    dogru = sum(x["dogru"] for x in sonuclar)
    return {"satirlar": sonuclar, "dogru": dogru, "toplam": len(sonuclar),
            "dogruluk": dogru / len(sonuclar) if sonuclar else 0.0,
            "turler": {t: (sum(v), len(v)) for t, v in sorted(turler.items())}}


def _md(metin: str) -> str:
    return metin.replace("|", "\\|").replace("\n", " ")


def tablo_md(sonuc: dict, sadece_yanlis: bool = False) -> str:
    s = ["| | Cümle | Beklenen | Aracın kararı | Neden |", "|---|---|---|---|---|"]
    for x in sonuc["satirlar"]:
        if sadece_yanlis and x["dogru"]:
            continue
        s.append(f"| {'✓' if x['dogru'] else '✗'} | {_md(x['cumle'])} | {etiket_adi(x['beklenen'])} | "
                 f"{etiket_adi(x['tahmin'])} | {_md(x['aciklama'])} |")
    return "\n".join(s)


def ozet_satiri(sonuc: dict) -> str:
    return f"{sonuc['dogru']}/{sonuc['toplam']} doğru (%{sonuc['dogruluk'] * 100:.0f})"


def tur_tablosu(sonuc: dict) -> str:
    s = ["| Tür | Doğru |", "|---|---|"]
    for t, (d, n) in sonuc["turler"].items():
        s.append(f"| {t} | {d}/{n} |")
    return "\n".join(s)


def konsol_yaz(sonuc: dict) -> str:
    satirlar = []
    for x in sonuc["satirlar"]:
        satirlar.append(f"{'✓' if x['dogru'] else '✗'} {x['cumle']}")
        satirlar.append(f"    beklenen: {etiket_adi(x['beklenen'])} | karar: {etiket_adi(x['tahmin'])} | "
                        f"{x['aciklama']}")
    satirlar.append("")
    satirlar.append("Sonuç: " + ozet_satiri(sonuc))
    return "\n".join(satirlar)
