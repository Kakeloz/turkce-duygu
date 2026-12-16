"""Komut satırı arayüzü.

Örnekler:
    turkce-duygu analiz kayit.mp3                       # eğitim gerektirmez: ses tonu + kelimeler
    turkce-duygu analiz dizi.mp4 --vokal-ayir --whisper large-v3-turbo --cihaz cuda
    turkce-duygu analiz kayit.mp3 --ses-modeli turev-hubert --metin-modeli sifir-atis
    turkce-duygu analiz kayit.wav --ses-modeli modeller/prozodi/prozodi_modeli.joblib --metinsiz
    turkce-duygu ozellik kayit.wav
    turkce-duygu egit veri/etiketler.csv --yontem ince-ayar --cikti modeller/benim_modelim
    turkce-duygu degerlendir veri/etiketler.csv --agirlik-ara
    turkce-duygu arayuz
"""

from __future__ import annotations

import argparse
import json
import sys

from .sabitler import VARSAYILAN_DIL, VARSAYILAN_TEMEL_MODEL, VARSAYILAN_WHISPER


def _analiz(a):
    from .analiz import analiz_et, json_yaz, tablo_yaz

    sonuc = analiz_et(a.ses, a.ses_modeli, whisper_modeli=a.whisper, dil=a.dil, metinsiz=a.metinsiz,
                      pencere_sn=a.pencere, cihaz=a.cihaz, metin_modeli=a.metin_modeli,
                      vokal_ayir=a.vokal_ayir, konusmaci_ayir=a.konusmaci_ayir, hf_token=a.hf_token,
                      konusmaci_sayisi=a.konusmaci_sayisi, whisper_ipucu=a.ipucu,
                      agirliklar=_agirlik_oku(a.agirliklar))
    if a.json:
        json_yaz(sonuc, a.json)
        print(f"JSON kaydedildi: {a.json}", file=sys.stderr)
    print(tablo_yaz(sonuc))


def _agirlik_oku(metin):
    """"ses_modeli=1,metin_modeli=0.6,cember=0.8" → sözlük"""
    if not metin:
        return None
    sonuc = {}
    for parca in metin.split(","):
        ad, _, deger = parca.partition("=")
        sonuc[ad.strip()] = float(deger)
    return sonuc


def _degerlendir(a):
    from .degerlendir import degerlendir, rapor_yaz

    rapor = degerlendir(a.csv, ses_modeli=a.ses_modeli, metin_modeli=a.metin_modeli, whisper_modeli=a.whisper,
                        cihaz=a.cihaz, agirlik_ara=a.agirlik_ara, cikti=a.json)
    print(rapor_yaz(rapor))


def _arayuz(a):
    from .arayuz import arayuz_olustur

    try:
        uygulama = arayuz_olustur(ses_modeli=a.ses_modeli, whisper_modeli=a.whisper,
                                  metin_modeli=a.metin_modeli, cihaz=a.cihaz)
    except ImportError:
        sys.exit('Arayüz için Gradio gerekli: pip install "turkce-duygu[arayuz]"')
    uygulama.launch(server_port=a.port, share=a.paylas, show_error=True)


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


def _model_secenekleri(p):
    p.add_argument("--ses-modeli", "--model", dest="ses_modeli",
                   help="Ses duygu modeli: turev-hubert, superb-er, eğitilmiş klasör, Hugging Face adı ya da .joblib")
    p.add_argument("--metin-modeli", default="sozluk",
                   help="Kelimelerden duygu: sozluk (varsayılan, internetsiz), sifir-atis, Hugging Face adı ya da yok")


def ana(argv=None):
    p = argparse.ArgumentParser(prog="turkce-duygu",
                                description="Türkçe konuşmadan metin, duygu ve ses özellikleri çıkarır.")
    alt = p.add_subparsers(dest="komut", required=True)

    an = alt.add_parser("analiz", help="Bir ses dosyasını analiz et (metin + duygu + ses özellikleri)")
    an.add_argument("ses", help="Ses dosyası (wav, mp3, m4a, ogg...)")
    _model_secenekleri(an)
    an.add_argument("--whisper", default=VARSAYILAN_WHISPER,
                    help="Whisper: tiny, base, small, medium, large-v3, large-v3-turbo, turkce-turbo ya da model adı")
    an.add_argument("--dil", default=VARSAYILAN_DIL, help="Konuşma dili (varsayılan: tr)")
    an.add_argument("--metinsiz", action="store_true", help="Whisper çalıştırma, sesi eşit parçalara bölerek analiz et")
    an.add_argument("--pencere", type=float, default=4.0, help="--metinsiz modda parça uzunluğu (sn)")
    an.add_argument("--json", help="Sonucu bu JSON dosyasına da yaz")
    an.add_argument("--cihaz", default="cpu", help="cpu ya da cuda")
    an.add_argument("--vokal-ayir", action="store_true",
                    help="Önce konuşmayı arka plan müziğinden ayır (Demucs; dizi/film sesleri için önerilir)")
    an.add_argument("--konusmaci-ayir", action="store_true",
                    help="Konuşmacıları ayır (pyannote; Hugging Face erişim anahtarı gerekir)")
    an.add_argument("--konusmaci-sayisi", type=int, help="Biliniyorsa konuşmacı sayısı")
    an.add_argument("--hf-token", help="Hugging Face erişim anahtarı (ya da HF_TOKEN ortam değişkeni)")
    an.add_argument("--ipucu", help="Whisper'a özel isimler gibi ipucu metni")
    an.add_argument("--agirliklar", help='Birleştirme ağırlıkları, ör. "ses_modeli=1,metin_modeli=0.6,cember=0.8"')
    an.set_defaults(fn=_analiz)

    de = alt.add_parser("degerlendir", help="Etiketli kliplerle doğruluğu ölç (her kaynak ayrı ayrı)")
    de.add_argument("csv", help="dosya,duygu[,konusmaci][,metin] sütunlu CSV")
    _model_secenekleri(de)
    de.add_argument("--whisper", help="CSV'de 'metin' sütunu yoksa sözleri bu Whisper modeliyle çıkar")
    de.add_argument("--agirlik-ara", action="store_true", help="Bu veriye en uygun birleştirme ağırlıklarını ara")
    de.add_argument("--json", help="Raporu bu JSON dosyasına da yaz")
    de.add_argument("--cihaz", default="cpu")
    de.set_defaults(fn=_degerlendir)

    ar = alt.add_parser("arayuz", help="Tarayıcıda açılan arayüzü başlat")
    _model_secenekleri(ar)
    ar.add_argument("--whisper", default=VARSAYILAN_WHISPER)
    ar.add_argument("--cihaz", default="cpu")
    ar.add_argument("--port", type=int, default=7860)
    ar.add_argument("--paylas", action="store_true", help="Geçici herkese açık bağlantı oluştur (dikkatli kullanın)")
    ar.set_defaults(fn=_arayuz)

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
