"""ornekler/*.csv cümlelerini analiz eder ve ornekler/metin_ornekleri.md raporunu yazar.

Kullanım:  python scripts/metin_ornekleri.py [--metin-modeli sozluk]
Sözlükte değişiklik yaptıktan sonra çalıştırın; rapor kendiliğinden güncellenir.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from turkce_duygu.metin_duygu import metin_modeli_yukle
from turkce_duygu.metin_olcum import cumleleri_oku, olc, ozet_satiri, tablo_md, tur_tablosu

KOK = Path(__file__).resolve().parent.parent
KUMELER = [
    ("metin_kontrol.csv", "Kontrol cümleleri",
     "Kurallar değiştirilmeden ÖNCE yazıldı. Ölçümden sonra sadece iki yaygın deyim (\"moralim bozuk\", "
     "\"çıldıracağım\") eklendi. Gerçek başarıya en yakın sayı budur."),
    ("metin_zor.csv", "Zor cümleler",
     "Kurallar yazıldıktan SONRA, bilerek zor seçildi: duygu kelimesi geçmeyen cümleler, ironi, günlük "
     "konuşma. İlk ölçümde 30'da 12 doğruydu; sonra sadece \"hiç bu kadar ...mamıştım\" yapısı düzeltildi "
     "(2 cümle). Aracın nerede zorlandığını gösterir."),
    ("metin_gelistirme.csv", "Geliştirme cümleleri",
     "Kurallar bu cümlelere bakılarak yazıldı, bu yüzden sonuç olduğundan iyi görünür. Her kuralın "
     "çalıştığını göstermek için var, başarı ölçüsü değildir."),
]


def ana():
    p = argparse.ArgumentParser()
    p.add_argument("--metin-modeli", default="sozluk")
    p.add_argument("--cikti", default=str(KOK / "ornekler" / "metin_ornekleri.md"))
    a = p.parse_args()
    model = metin_modeli_yukle(a.metin_modeli)

    sonuclar = [(dosya, baslik, aciklama, olc(model, cumleleri_oku(KOK / "ornekler" / dosya)))
                for dosya, baslik, aciklama in KUMELER]
    s = ["# Metinden duygu: örnek cümleler ve sonuçlar", "",
         f"Metin modeli: `{a.metin_modeli}` · bu dosya `python scripts/metin_ornekleri.py` ile "
         "yeniden üretilir.", "",
         "Araç her cümle için dört duygudan birini (kızgın, mutlu, üzgün, sakin) seçer. İki duygu birbirine "
         "çok yakınsa sadece yönü söyler: **olumsuz** (kızgın ya da üzgün) ya da **olumlu** (mutlu ya da "
         "sakin). Duygu ipucu bulamazsa **duygu yok** der; tahmin uydurmaz.", "",
         "Doğru sayma kuralı: \"olumsuz\" beklenen cümlede kızgın ya da üzgün demek doğrudur. \"Mutlu\" beklenen "
         "cümlede sadece \"olumlu\" demek yanlış sayılır.", "",
         "## Özet", "", "| Küme | Sonuç | Not |", "|---|---|---|"]
    for dosya, baslik, aciklama, r in sonuclar:
        s.append(f"| {baslik} (`{dosya}`) | {ozet_satiri(r)} | {aciklama} |")
    s += ["", "Önceki sürüm (v0.2) aynı kümelerde: geliştirme 56'da 35, kontrol 30'da 18 doğruydu.", "",
          "**Gerçek konuşmada** sözler Whisper ile yazıya dökülür ve yazım hataları olabilir; ayrıca karar "
          "ses tonuyla birleştirilir. Bu sayılar sadece yazılı cümleler içindir.", ""]
    for dosya, baslik, aciklama, r in sonuclar:
        s += [f"## {baslik}: {ozet_satiri(r)}", "", aciklama, "", tablo_md(r), "", "Türe göre:", "",
              tur_tablosu(r), ""]
    Path(a.cikti).write_text("\n".join(s), encoding="utf-8")
    for dosya, baslik, _, r in sonuclar:
        print(f"{baslik}: {ozet_satiri(r)}")
    print(f"Yazıldı: {a.cikti}")


if __name__ == "__main__":
    ana()
