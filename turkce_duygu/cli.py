"""Komut satırı arayüzü.

Örnekler:
    turkce-duygu analiz kayit.mp3 --model modeller/benim_modelim
    turkce-duygu analiz kayit.wav --model modeller/prozodi/prozodi_modeli.joblib --metinsiz
    turkce-duygu ozellik kayit.wav
    turkce-duygu egit veri/etiketler.csv --yontem ince-ayar --cikti modeller/benim_modelim
"""

from __future__ import annotations

import argparse
import json
import sys

from .sabitler import VARSAYILAN_DIL, VARSAYILAN_TEMEL_MODEL, VARSAYILAN_WHISPER


def _analiz(a):
    from .analiz import analiz_et, json_yaz, tablo_yaz

    sonuc = analiz_et(a.ses, a.model, whisper_modeli=a.whisper, dil=a.dil, metinsiz=a.metinsiz,
                      pencere_sn=a.pencere, cihaz=a.cihaz)
    if a.json:
        json_yaz(sonuc, a.json)
        print(f"JSON kaydedildi: {a.json}", file=sys.stderr)
    print(tablo_yaz(sonuc))


def _ozellik(a):
    from .prozodi import prozodi_cikar
    from .ses import ses_yukle

    print(json.dumps(prozodi_cikar(ses_yukle(a.ses)).sozluk(), ensure_ascii=False, indent=2))


def _egit(a):
    from .egitim import ince_ayar, prozodi_egit

    if a.yontem == "prozodi":
        prozodi_egit(a.csv, a.cikti, test_orani=a.test_orani, tohum=a.tohum)
    else:
        ince_ayar(a.csv, a.cikti, temel_model=a.temel_model, devir=a.devir, grup=a.grup,
                  ogrenme_hizi=a.ogrenme_hizi, en_uzun_sn=a.en_uzun, kodlayiciyi_dondur=a.kodlayiciyi_dondur,
                  test_orani=a.test_orani, tohum=a.tohum, cihaz=a.cihaz)


def ana(argv=None):
    p = argparse.ArgumentParser(prog="turkce-duygu",
                                description="Türkçe konuşmadan metin, duygu ve ses özellikleri çıkarır.")
    alt = p.add_subparsers(dest="komut", required=True)

    an = alt.add_parser("analiz", help="Bir ses dosyasını analiz et (metin + duygu + ses özellikleri)")
    an.add_argument("ses", help="Ses dosyası (wav, mp3, m4a, ogg...)")
    an.add_argument("--model", help="Duygu modeli: eğitilmiş klasör, Hugging Face adı ya da .joblib dosyası")
    an.add_argument("--whisper", default=VARSAYILAN_WHISPER, help="Whisper boyutu: tiny, base, small, medium, large-v3")
    an.add_argument("--dil", default=VARSAYILAN_DIL, help="Konuşma dili (varsayılan: tr)")
    an.add_argument("--metinsiz", action="store_true", help="Whisper çalıştırma, sesi eşit parçalara bölerek analiz et")
    an.add_argument("--pencere", type=float, default=4.0, help="--metinsiz modda parça uzunluğu (sn)")
    an.add_argument("--json", help="Sonucu bu JSON dosyasına da yaz")
    an.add_argument("--cihaz", default="cpu", help="cpu ya da cuda")
    an.set_defaults(fn=_analiz)

    oz = alt.add_parser("ozellik", help="Sadece ses özelliklerini (şiddet, perde, hız, duraklama) göster")
    oz.add_argument("ses")
    oz.set_defaults(fn=_ozellik)

    eg = alt.add_parser("egit", help="Etiketli Türkçe veriyle duygu modeli eğit")
    eg.add_argument("csv", help="Etiket dosyası (dosya,duygu,konusmaci sütunları)")
    eg.add_argument("--yontem", choices=["ince-ayar", "prozodi"], default="ince-ayar")
    eg.add_argument("--cikti", required=True, help="Modelin kaydedileceği klasör")
    eg.add_argument("--temel-model", default=VARSAYILAN_TEMEL_MODEL)
    eg.add_argument("--devir", type=int, default=10, help="Verinin üzerinden kaç kez geçilecek")
    eg.add_argument("--grup", type=int, default=8, help="Bir adımda işlenen örnek sayısı")
    eg.add_argument("--ogrenme-hizi", type=float, default=3e-5)
    eg.add_argument("--en-uzun", type=float, default=6.0, help="Eğitimde bir sesin en uzun kısmı (sn)")
    eg.add_argument("--kodlayiciyi-dondur", action="store_true",
                    help="Sadece sınıflandırıcıyı eğit (CPU'da hızlı, daha az doğru)")
    eg.add_argument("--test-orani", type=float, default=0.2)
    eg.add_argument("--tohum", type=int, default=42)
    eg.add_argument("--cihaz", default=None)
    eg.set_defaults(fn=_egit)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    ana()
