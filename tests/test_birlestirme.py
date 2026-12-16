"""Ses tonu + kelime birleştirme, Türkçe sözlük ve Whisper yardımcıları için internetsiz testler."""

import numpy as np
import pytest
import soundfile as sf

from turkce_duygu.birlestirme import (Taban, birlestir, cember_olasiliklari, dort_duyguya_indir,
                                      enerji_hesapla, taban_hesapla)
from turkce_duygu.konusmaci import konusmaci_ata
from turkce_duygu.metin_duygu import SifirAtisMetinModeli, SozlukMetinModeli, etiketleri_birlestir
from turkce_duygu.prozodi import prozodi_cikar
from turkce_duygu.yaziya_dok import Kelime, Parca, parcalari_bol, tekrari_temizle, uydurma_mi

SR = 16_000


def _en(olas):
    return max(olas, key=olas.get)


# --- Türkçe sözlük -----------------------------------------------------------------
@pytest.mark.parametrize("metin,beklenen", [
    ("Bıktım artık, yeter! Bu ne rezalet.", "kizgin"),
    ("Çok mutluyum, harika bir gün!", "mutlu"),
    ("Annem vefat etti, çok üzgünüm.", "uzgun"),
    ("Tamam, sorun yok, merak etme.", "sakin"),
])
def test_sozluk_temel_duygular(metin, beklenen):
    s = SozlukMetinModeli().tahmin(metin)
    assert _en(s.olasiliklar) == beklenen


def test_sozluk_olumsuzluk_cevirir():
    m = SozlukMetinModeli()
    assert m.tahmin("Çok mutluyum").degerlik > 0
    assert m.tahmin("Hiç mutlu değilim").degerlik < 0
    assert m.tahmin("Kötü değil").degerlik > 0


def test_sozluk_kisa_kokleri_karistirmaz():
    # "kız" (çocuk) kızgınlık, "seviye" sevgi sayılmamalı
    s = SozlukMetinModeli().tahmin("Kızım okula gitti, seviyesi yükseldi.")
    assert s.olasiliklar is None and s.degerlik is None


def test_sozluk_buyuk_harf_turkce():
    assert SozlukMetinModeli().tahmin("İNANILMAZ MUTLUYUM").degerlik > 0


def test_sozluk_ipucu_yoksa_bos():
    s = SozlukMetinModeli().tahmin("Yarın saat üçte toplantı var.")
    assert s.olasiliklar is None and s.degerlik is None


# --- Hugging Face model çıktılarını eşleme -------------------------------------------
def test_duygu_etiketleri_dort_duyguya():
    s = etiketleri_birlestir([{"label": "anger", "score": 0.7}, {"label": "joy", "score": 0.2},
                              {"label": "fear", "score": 0.1}])
    assert _en(s.olasiliklar) == "kizgin" and s.degerlik < 0


def test_olumlu_olumsuz_modeli_sadece_degerlik_verir():
    s = etiketleri_birlestir([{"label": "positive", "score": 0.9}, {"label": "negative", "score": 0.1}])
    assert s.olasiliklar is None and s.degerlik == pytest.approx(0.8)


def test_tanimadik_etiketler_yok_sayilir():
    s = etiketleri_birlestir([{"label": "LABEL_0", "score": 1.0}])
    assert s.olasiliklar is None and s.degerlik is None


def test_sifir_atis_sahte_modelle():
    def sahte(metin, candidate_labels, hypothesis_template, multi_label):
        assert "{}" in hypothesis_template
        return {"labels": ["üzüntü", "sakinlik", "öfke", "sevinç"], "scores": [0.7, 0.1, 0.1, 0.1]}

    s = SifirAtisMetinModeli(pipeline_nesnesi=sahte).tahmin("Bugün çok kötü bir haber aldım")
    assert _en(s.olasiliklar) == "uzgun" and s.degerlik < 0


def test_ses_modeli_etiketleri_indirgenir():
    d = dort_duyguya_indir({"notr": 0.6, "kizgin": 0.3, "saskin": 0.1})
    assert d["sakin"] == pytest.approx(0.6 / 0.9) and sum(d.values()) == pytest.approx(1.0)


# --- Enerji ve çember ----------------------------------------------------------------
def _konusma(f0, genlik, hece_hizi, sure=2.5):
    """Hece hızında genliği dalgalanan, perdesi oynayan yapay ses."""
    t = np.arange(int(SR * sure)) / SR
    perde = f0 * (1 + 0.08 * np.sin(2 * np.pi * 1.3 * t))
    faz = 2 * np.pi * np.cumsum(perde) / SR
    zarf = 0.55 + 0.45 * np.sin(2 * np.pi * hece_hizi * t)
    return (genlik * zarf * np.sin(faz)).astype(np.float32)


def test_enerji_yuksek_hizli_seste_artar():
    olagan = [prozodi_cikar(_konusma(180, 0.1, 4)) for _ in range(3)]
    taban = taban_hesapla(olagan)
    enerjik, _ = enerji_hesapla(prozodi_cikar(_konusma(240, 0.4, 7)), taban)
    durgun, _ = enerji_hesapla(prozodi_cikar(_konusma(150, 0.03, 2.5)), taban)
    assert enerjik > 0.3 and durgun < -0.3


def test_tek_parcada_genel_olcu_kullanilir():
    enerji, katki = enerji_hesapla(prozodi_cikar(_konusma(200, 0.2, 5)), Taban(parca_sayisi=1))
    assert enerji is not None and "siddet_db" not in katki  # mikrofon seviyesine güvenilmez


def test_cember_ceyrekleri():
    assert _en(cember_olasiliklari(0.8, -0.8)) == "kizgin"
    assert _en(cember_olasiliklari(0.8, 0.8)) == "mutlu"
    assert _en(cember_olasiliklari(-0.8, -0.8)) == "uzgun"
    assert _en(cember_olasiliklari(-0.8, 0.8)) == "sakin"
    assert cember_olasiliklari(None, None) is None


def test_birlestirme_uyum_ve_celiski():
    k = birlestir({"cember": cember_olasiliklari(0.8, -0.8),
                   "metin_modeli": {"kizgin": .7, "mutlu": .1, "uzgun": .1, "sakin": .1}})
    assert k.duygu == "kizgin" and k.uyumlu
    # Ses enerjik ve olumsuz, ama kelimeler mutlu (ör. alaycı konuşma): çelişki işaretlenmeli
    k = birlestir({"cember": cember_olasiliklari(0.8, -0.8),
                   "metin_modeli": {"kizgin": .05, "mutlu": .85, "uzgun": .05, "sakin": .05}})
    assert not k.uyumlu


def test_tek_kaynak_sifir_diyerek_karari_yok_etmez():
    k = birlestir({"ses_modeli": {"kizgin": 1.0, "mutlu": 0, "uzgun": 0, "sakin": 0},
                   "metin_modeli": {"kizgin": 0.0, "mutlu": 1.0, "uzgun": 0, "sakin": 0}})
    assert set(k.olasiliklar) == {"kizgin", "mutlu", "uzgun", "sakin"}
    assert k.olasiliklar["kizgin"] > 0.1 and k.olasiliklar["mutlu"] > 0.1


# --- Whisper yardımcıları --------------------------------------------------------------
def test_uydurma_cumleler_ayiklanir():
    assert uydurma_mi("İzlediğiniz için teşekkürler.")
    assert uydurma_mi("Altyazı M.K.")
    assert not uydurma_mi("İzlediğiniz için teşekkürler ama asıl konuya gelelim, bugün çok önemli bir şey var.")
    assert not uydurma_mi("Bugün hava çok güzel.")


def test_tekrar_dongusu_temizlenir():
    assert tekrari_temizle("evet evet") == "evet evet"
    assert tekrari_temizle("bir şey bir şey bir şey bir şey dedi") == "bir şey bir şey dedi"


def test_uzun_parca_cumle_sonundan_bolunur():
    kelimeler, t = [], 0.0
    for i, w in enumerate("Sakin bir gün geçirdik. Sonra her şey değişti ve çok kızdım!".split()):
        kelimeler.append(Kelime(t, t + 0.9, w))
        t += 1.0 + (1.0 if w.endswith(".") else 0)
    p = Parca(0.0, kelimeler[-1].bitis, " ".join(w.metin for w in kelimeler), kelimeler)
    bolunmus = parcalari_bol([p], en_uzun=8.0)
    assert len(bolunmus) == 2
    assert bolunmus[0].metin.endswith("geçirdik.")
    assert all(b.bitis - b.baslangic >= 1.5 for b in bolunmus)


def test_konusmaci_en_cok_ortusene_atanir():
    bolgeler = [(0, 3, "A"), (3, 10, "B")]
    assert konusmaci_ata(2.0, 6.0, bolgeler) == "B"
    assert konusmaci_ata(20, 21, bolgeler) is None


# --- Uçtan uca (Whisper'sız, verilen metinle) ------------------------------------------
def test_analiz_uctan_uca_egitimsiz(tmp_path):
    from turkce_duygu.analiz import analiz_et, tablo_yaz

    parcalar_ses = [_konusma(180, 0.1, 4), _konusma(250, 0.4, 7), _konusma(150, 0.03, 2.5),
                    _konusma(180, 0.1, 4)]
    metinler = ["Tamam, olur.", "Bıktım artık, yeter!", "Çok üzgünüm, özledim.", "Yarın görüşürüz."]
    yol = tmp_path / "kayit.wav"
    sf.write(yol, np.concatenate(parcalar_ses), SR)
    parcalar, t = [], 0.0
    for s, m in zip(parcalar_ses, metinler):
        parcalar.append((t, t + len(s) / SR, m))
        t += len(s) / SR
    sonuc = analiz_et(yol, parcalar=parcalar)
    p = sonuc["parcalar"]
    assert p[1]["duygu"] == "kizgin"
    assert p[2]["duygu"] == "uzgun"
    assert "duygu" not in p[3] and "enerji_tahmini" in p[3]  # kelimede ipucu yok, olağan ton
    assert "Kızgın" in tablo_yaz(sonuc)


def test_whisper_ciktisi_suzulur():
    from types import SimpleNamespace as N

    from turkce_duygu.yaziya_dok import whisper_parcalarini_cevir

    w = [N(start=0.0, end=0.5, word=" Merhaba", probability=0.9)]
    ham = [
        N(start=0.0, end=1.0, text=" Merhaba", words=w, no_speech_prob=0.1, avg_logprob=-0.2, compression_ratio=1.1),
        N(start=5.0, end=7.0, text=" İzlediğiniz için teşekkürler.", words=[], no_speech_prob=0.7,
          avg_logprob=-1.2, compression_ratio=1.0),
        N(start=8.0, end=9.0, text=" hı hı", words=[], no_speech_prob=0.8, avg_logprob=-1.5, compression_ratio=1.0),
    ]
    p = whisper_parcalarini_cevir(ham)
    assert [x.metin for x in p] == ["Merhaba", "hı hı"]
    assert p[0].kelimeler[0].metin == "Merhaba" and not p[0].supheli and p[1].supheli


def test_arayuz_kurulur():
    pytest.importorskip("gradio")
    from turkce_duygu.arayuz import _tablo_satirlari, arayuz_olustur

    assert arayuz_olustur(analiz_fonksiyonu=lambda *a, **k: None) is not None
    satir = _tablo_satirlari({"parcalar": [{"baslangic": 0, "bitis": 1.5, "metin": "Yeter!", "duygu": "kizgin",
                                            "duygu_adi": "Kızgın", "guven": 0.8, "ses_yorumu": "enerjik",
                                            "kelime_yorumu": "olumsuz", "kaynaklar_uyumlu": True}]})
    assert satir[0][3] == "Kızgın (%80)"
