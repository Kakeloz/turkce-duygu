"""Eğitim verisi okuma.

Veri biçimi: bir CSV dosyası (UTF-8), en az iki sütun:

    dosya,duygu,konusmaci
    sesler/k1_kizgin_001.wav,kizgin,k1
    sesler/k2_mutlu_014.wav,mutlu,k2

- dosya: ses dosyasının yolu (CSV'nin bulunduğu klasöre göre ya da tam yol)
- duygu: etiket (kizgin, sakin, mutlu, uzgun ... İngilizce "angry", "happy" gibi adlar da otomatik çevrilir)
- konusmaci: (isteğe bağlı ama önerilir) konuşmacı kimliği. Verilirse test kümesi
  eğitimde hiç duyulmamış kişilerden seçilir; böylece doğruluk gerçekçi ölçülür.
- metin: (isteğe bağlı) klipte söylenen sözler. `degerlendir` komutu bunu kullanır;
  yoksa ve --whisper verilirse sözler Whisper ile çıkarılır.
"""

from __future__ import annotations

import csv
import io
import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .sabitler import DUYGULAR, etiket_cevir


@dataclass
class Ornek:
    dosya: Path
    duygu: str
    konusmaci: str | None
    metin: str | None = None


def csv_satirlari(csv_yolu: str | Path) -> tuple[list[str], list[dict]]:
    """CSV'yi okur. Türkçe Excel'in noktalı virgüllü ve Windows-1254 kodlu dosyalarını da tanır."""
    ham = Path(csv_yolu).read_bytes()
    try:
        icerik = ham.decode("utf-8-sig")
    except UnicodeDecodeError:
        icerik = ham.decode("cp1254", "replace")
    baslik = icerik.split("\n", 1)[0]
    ayrac = max(",;\t", key=baslik.count)
    okuyucu = csv.DictReader(io.StringIO(icerik, newline=""), delimiter=ayrac)
    okuyucu.fieldnames = [(b or "").strip().lower() for b in okuyucu.fieldnames or []]
    satirlar = [s for s in okuyucu if any(isinstance(d, str) and d.strip() for d in s.values())]
    return list(okuyucu.fieldnames), satirlar


def etiketleri_cevir(yazilanlar: list[str]) -> list[str]:
    """Etiketleri çevirir; tanınmayan varsa hepsini tek hatada, satır numarasıyla bildirir."""
    etiketler = [etiket_cevir(y or "") for y in yazilanlar]
    hatali = [f"satır {i + 2}: \"{y}\"" for i, (y, e) in enumerate(zip(yazilanlar, etiketler)) if e is None]
    if hatali:
        raise ValueError(f"{len(hatali)} satırda duygu tanınmadı ({'; '.join(hatali[:5])}). "
                         f"Kullanılabilecek duygular: {', '.join(DUYGULAR)} (ya da notr, korku, saskin, igrenme).")
    return etiketler


def manifest_oku(csv_yolu: str | Path) -> list[Ornek]:
    csv_yolu = Path(csv_yolu)
    kok = csv_yolu.parent
    basliklar, satirlar = csv_satirlari(csv_yolu)
    if "dosya" not in basliklar or "duygu" not in basliklar:
        raise ValueError("CSV'de en az 'dosya' ve 'duygu' sütunları olmalı.")
    ornekler = []
    for satir, etiket in zip(satirlar, etiketleri_cevir([s["duygu"] for s in satirlar])):
        yol = Path((satir["dosya"] or "").strip())
        if not yol.is_absolute():
            yol = kok / yol
        ornekler.append(Ornek(yol, etiket, (satir.get("konusmaci") or "").strip() or None,
                              (satir.get("metin") or "").strip() or None))
    eksik = [o.dosya for o in ornekler if not o.dosya.exists()]
    if eksik:
        raise FileNotFoundError(f"{len(eksik)} ses dosyası bulunamadı, ilki: {eksik[0]}")
    return ornekler


def _test_konusmacilari(ornekler: list[Ornek], konusmacilar: list[str], test_orani: float,
                        rnd: random.Random) -> set[str]:
    """Rastgele konuşmacı grupları dener; her duygunun iki tarafta da bulunduğu grubu seçer.

    Tek bir rastgele seçimde testte (ya da eğitimde) bir duygu hiç bulunmayabilir; o zaman
    ölçülen doğruluk o duygu hakkında bir şey söylemez. Eşitlikte duygu oranı en dengeli olan seçilir.
    """
    n_test = max(1, round(len(konusmacilar) * test_orani))
    toplam = Counter(o.duygu for o in ornekler)
    kisi = {k: Counter(o.duygu for o in ornekler if o.konusmaci == k) for k in konusmacilar}
    en_iyi, secilen = None, None
    for _ in range(200):
        aday = rnd.sample(konusmacilar, n_test)
        test = sum((kisi[k] for k in aday), Counter())
        eksik = sum((test[d] == 0) + (test[d] == toplam[d]) for d in toplam)
        sapma = sum(abs(test[d] / toplam[d] - test_orani) for d in toplam)
        if en_iyi is None or (eksik, sapma) < en_iyi:
            en_iyi, secilen = (eksik, sapma), set(aday)
    return secilen


def bol(ornekler: list[Ornek], test_orani: float = 0.2, tohum: int = 42):
    """Konuşmacı bilgisi varsa konuşmacıya göre, yoksa duyguya göre dengeli böler."""
    rnd = random.Random(tohum)
    konusmacilar = sorted({o.konusmaci for o in ornekler if o.konusmaci})
    if len(konusmacilar) >= 3 and all(o.konusmaci for o in ornekler):
        test_k = _test_konusmacilari(ornekler, konusmacilar, test_orani, rnd)
        egitim = [o for o in ornekler if o.konusmaci not in test_k]
        test = [o for o in ornekler if o.konusmaci in test_k]
        return egitim, test, f"konuşmacıya göre (test konuşmacıları: {', '.join(sorted(test_k))})"
    egitim, test = [], []
    gruplar: dict[str, list[Ornek]] = {}
    for o in ornekler:
        gruplar.setdefault(o.duygu, []).append(o)
    for liste in gruplar.values():
        rnd.shuffle(liste)
        n = min(max(1, round(len(liste) * test_orani)), len(liste) - 1)  # eğitimde en az bir örnek kalsın
        test += liste[:n]
        egitim += liste[n:]
    return egitim, test, "rastgele, duyguya göre dengeli (konuşmacı bilgisi yok: sonuç iyimser olabilir)"


def ozet(ornekler: list[Ornek]) -> str:
    sayim = Counter(o.duygu for o in ornekler)
    return ", ".join(f"{k}: {v}" for k, v in sorted(sayim.items()))
