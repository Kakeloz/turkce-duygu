"""Duyguya göre klasörlenmiş ses dosyalarından eğitim CSV'si oluşturur.

Birçok veri seti (örneğin TurEV-DB) şöyle düzenlenir:

    Sound Source/
        Angry/  *.wav
        Calm/   *.wav
        Happy/  *.wav
        Sad/    *.wav

Klasör adları otomatik olarak Türkçe etiketlere çevrilir (Angry → kizgin ...).
Konuşmacı kimliği dosya adından bir düzenli ifadeyle (regex) alınabilir; konuşmacı
bilgisi olursa test, eğitimde hiç duyulmamış kişilerle yapılır (daha dürüst sonuç).

Kullanım:
    python scripts/klasorden_csv.py "TurEV-DB/Sound Source" veri/turev.csv
    python scripts/klasorden_csv.py klasor veri.csv --konusmaci-regex "^([A-Za-z]+\\d*)_"
"""

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from turkce_duygu.sabitler import ETIKET_ESLEME  # noqa: E402

UZANTILAR = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("kok", help="İçinde duygu adlı alt klasörler olan klasör")
    p.add_argument("csv", help="Oluşturulacak CSV dosyası")
    p.add_argument("--konusmaci-regex", help="Dosya adından konuşmacıyı alan regex (ilk grup)")
    a = p.parse_args()

    kok, cikti = Path(a.kok), Path(a.csv)
    desen = re.compile(a.konusmaci_regex) if a.konusmaci_regex else None
    satirlar, bilinmeyen = [], set()
    for klasor in sorted(d for d in kok.iterdir() if d.is_dir()):
        etiket = ETIKET_ESLEME.get(klasor.name.lower())
        if not etiket:
            bilinmeyen.add(klasor.name)
            continue
        for dosya in sorted(klasor.rglob("*")):
            if dosya.suffix.lower() not in UZANTILAR:
                continue
            konusmaci = ""
            if desen and (m := desen.search(dosya.name)):
                konusmaci = m.group(1)
            satirlar.append({"dosya": str(dosya.resolve()), "duygu": etiket, "konusmaci": konusmaci})
    cikti.parent.mkdir(parents=True, exist_ok=True)
    with open(cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["dosya", "duygu", "konusmaci"])
        w.writeheader()
        w.writerows(satirlar)
    print(f"{len(satirlar)} dosya yazıldı: {cikti}")
    if bilinmeyen:
        print(f"Tanınmayan klasörler atlandı: {', '.join(sorted(bilinmeyen))}")


if __name__ == "__main__":
    main()
