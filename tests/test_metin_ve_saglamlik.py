"""v0.3 testleri: metinden duygu kuralları, örnek cümle kümeleri, dosya okuma, toplu analiz.

Hepsi internetsiz çalışır.  Çalıştırma:  pytest -q
"""

import csv
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from turkce_duygu.metin_duygu import KarmaMetinModeli, MetinSonucu, SozlukMetinModeli, metin_modeli_yukle
from turkce_duygu.metin_olcum import cumleleri_oku, dogru_mu, olc

KOK = Path(__file__).resolve().parent.parent
SR = 16_000
M = SozlukMetinModeli()


def etiket(metin):
    return M.tahmin(metin).etiket


@pytest.mark.parametrize("metin, beklenen", [
    ("Mutlu değilim.", "uzgun"),
    ("Hiç mutlu değilim.", "uzgun"),
    ("Hiç eğlenmedim.", "uzgun"),
    ("Hiç bu kadar eğlenmemiştim!", "mutlu"),          # "hayatımın en..." yapısı ters çevrilmez
    ("Kızgın değilim, sadece yorgunum.", "uzgun"),
    ("Bu adam beni deli ediyor.", "kizgin"),           # deyim
    ("Kalbimi kırdın.", "uzgun"),
    ("Havalara uçuyorum!", "mutlu"),
    ("Mideme bulandı, iğrenç.", "kizgin"),             # iğrenme → kızgın tarafı
    ("Ödüm koptu.", "uzgun"),                          # korku → üzgün tarafı
])
def test_kurallar(metin, beklenen):
    assert etiket(metin) == beklenen


def test_soru_konusanin_duygusu_degildir():
    s = M.tahmin("Mutlu musun?")
    assert s.etiket == "yok" and "soru" in s.aciklama


def test_degil_mi_olumsuzluk_sayilmaz():
    assert M.tahmin("Çok güzel değil mi?").degerlik > 0


def test_ironi_yakalanir():
    s = M.tahmin("Harika ya, yine otobüsü kaçırdım.")
    assert s.ironi and s.etiket == "kizgin"


def test_ama_sonrasi_agir_basar():
    assert M.tahmin("Güzel bir gündü ama sonunda çok üzüldüm.").degerlik < 0


def test_virgul_olumsuzlugu_tasimaz():
    # "yok" sadece kendi cümle parçasını etkiler
    assert etiket("Bugün çok mutluyum, hiç derdim yok.") == "mutlu"


def test_sebep_bildiren_duygu_baskin():
    assert etiket("Mutluluktan ağladım.") == "mutlu"


def test_emoji():
    assert etiket("Sınav bitti 🎉🎉") == "mutlu"
    assert etiket("Yine mi 😡") == "kizgin"


def test_aciklama_ve_ince_duygu():
    s = M.tahmin("Çok korkuyorum.")
    assert "korku" in s.aciklama and s.ince.get("korku", 0) > 0


def test_eski_alanlar_korunur():
    s = M.tahmin("Bugün çok mutluyum.")
    olas, degerlik, ipuclari = s.olasiliklar, s.degerlik, s.ipuclari
    assert max(olas, key=olas.get) == "mutlu" and degerlik > 0 and ipuclari


def test_kontrol_kumesi_basarisi_dusmez():
    sonuc = olc(M, cumleleri_oku(KOK / "ornekler" / "metin_kontrol.csv"))
    assert sonuc["dogru"] >= 28, sonuc["dogru"]


def test_gelistirme_kumesi_tam():
    sonuc = olc(M, cumleleri_oku(KOK / "ornekler" / "metin_gelistirme.csv"))
    yanlis = [x["cumle"] for x in sonuc["satirlar"] if not x["dogru"]]
    assert not yanlis, yanlis


def test_grup_etiketi_dogru_sayilir():
    assert dogru_mu("olumsuz", "kizgin") and dogru_mu("olumsuz", "uzgun")
    assert not dogru_mu("mutlu", "olumlu")


class _Bozuk:
    ad = "bozuk"

    def tahmin(self, metin):
        raise RuntimeError("model çöktü")


class _Sabit:
    ad = "sabit"

    def tahmin(self, metin):
        return MetinSonucu({"kizgin": 0.1, "mutlu": 0.7, "uzgun": 0.1, "sakin": 0.1}, 0.6, [])


def test_karma_model_cokerse_sozluk_kullanilir():
    s = KarmaMetinModeli(_Bozuk()).tahmin("Çok üzgünüm.")
    assert s.etiket == "uzgun"


def test_karma_model_olumsuzlukta_sozluge_guvenir():
    # Dil modeli "mutlu" dese de sözlük olumsuzluğu gördüğü için sonuç olumsuz tarafa kayar
    s = KarmaMetinModeli(_Sabit()).tahmin("Hiç mutlu değilim.")
    assert s.degerlik < 0.6 and "dil modeli" in s.aciklama


def test_model_yuklenemezse_sozlukle_devam(monkeypatch):
    import turkce_duygu.metin_duygu as md

    def patla(*a, **k):
        raise OSError("internet yok")

    monkeypatch.setattr(md, "SifirAtisMetinModeli", patla)
    with pytest.warns(UserWarning):
        m = metin_modeli_yukle("sifir-atis")
    assert isinstance(m, SozlukMetinModeli) and "sözlükle devam" in m.uyari


# --- Dosya okuma ve toplu analiz -------------------------------------------------------------

def _ses(yol, sure=4.0):
    t = np.arange(int(SR * sure)) / SR
    x = (0.3 * np.sin(2 * np.pi * (140 + 40 * np.sin(2 * np.pi * 2 * t)) * t)).astype(np.float32)
    sf.write(yol, x, SR)


def test_bozuk_ve_bos_dosya_anlasilir_hata(tmp_path):
    from turkce_duygu.ses import SesOkumaHatasi, ses_yukle

    (tmp_path / "bos.wav").write_bytes(b"")
    with pytest.raises(SesOkumaHatasi, match="boş"):
        ses_yukle(tmp_path / "bos.wav")
    with pytest.raises(FileNotFoundError):
        ses_yukle(tmp_path / "yok.mp3")


def test_mp3_okunur(tmp_path):
    import subprocess

    from turkce_duygu.ses import ffmpeg_bul, ses_yukle

    ffmpeg = ffmpeg_bul()
    if not ffmpeg:
        pytest.skip("ffmpeg yok")
    _ses(tmp_path / "a.wav")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(tmp_path / "a.wav"), str(tmp_path / "a.mp3")],
                   check=True)
    assert abs(len(ses_yukle(tmp_path / "a.mp3")) / SR - 4.0) < 0.2


def test_toplu_analiz(tmp_path):
    from turkce_duygu.toplu import toplu_analiz

    klasor = tmp_path / "kayitlar"
    (klasor / "alt").mkdir(parents=True)
    _ses(klasor / "a.wav")
    _ses(klasor / "alt" / "b.wav")
    (klasor / "bozuk.wav").write_bytes(b"ses degil")
    (klasor / "not.txt").write_text("x")
    sonuc = toplu_analiz(klasor, tmp_path / "cikti", ilerleme=lambda *_: None, metinsiz=True)
    assert sonuc == {"dosya_sayisi": 3, "basarili": 2, "hatali": 1, "cikti": str(tmp_path / "cikti")}
    with open(tmp_path / "cikti" / "ozet.csv", encoding="utf-8-sig") as f:
        ozet = list(csv.DictReader(f))
    assert sorted(o["durum"] for o in ozet) == ["hata", "tamam", "tamam"]
    assert json.loads((tmp_path / "cikti" / "alt__b.json").read_text(encoding="utf-8"))["parcalar"]


def test_whisper_yoksa_ses_tonuyla_devam(tmp_path, monkeypatch):
    import turkce_duygu.yaziya_dok as yd
    from turkce_duygu.analiz import analiz_et

    def patla(*a, **k):
        raise ConnectionError("indirilemedi")

    monkeypatch.setattr(yd, "yaziya_dok", patla)
    _ses(tmp_path / "a.wav")
    sonuc = analiz_et(tmp_path / "a.wav")
    assert sonuc["parcalar"] and any("Yazıya dökme yapılamadı" in n for n in sonuc["notlar"])
    assert sonuc["whisper_modeli"] is None


def test_ses_modeli_yoksa_devam(tmp_path):
    from turkce_duygu.analiz import analiz_et

    _ses(tmp_path / "a.wav")
    sonuc = analiz_et(tmp_path / "a.wav", ses_modeli=str(tmp_path / "olmayan_model"),
                      parcalar=[(0, 2, "Çok mutluyum"), (2, 4, "Çok üzgünüm")])
    assert any("yüklenemedi" in n for n in sonuc["notlar"])
    assert [p["duygu"] for p in sonuc["parcalar"]] == ["mutlu", "uzgun"]


def test_csv_ve_zaman_cizelgesi(tmp_path):
    from turkce_duygu.analiz import analiz_et, csv_yaz, parca_satirlari
    from turkce_duygu.arayuz import zaman_cizelgesi_html

    _ses(tmp_path / "a.wav")
    sonuc = analiz_et(tmp_path / "a.wav", parcalar=[(0, 2, "Harika ya, yine otobüsü kaçırdım", "A"),
                                                    (2, 4, "Çok üzüldüm <b>", "B")])
    csv_yaz(parca_satirlari(sonuc), tmp_path / "s.csv")
    with open(tmp_path / "s.csv", encoding="utf-8-sig") as f:
        satirlar = list(csv.DictReader(f))
    assert satirlar[0]["ironi_suphesi"] == "True" and satirlar[1]["konusmaci"] == "B"
    h = zaman_cizelgesi_html(sonuc)
    assert ">A<" in h and ">B<" in h and "<b>" not in h  # metin HTML olarak kaçırılır


def test_kontrol_calisir():
    from turkce_duygu.kontrol import kontrol_et, kontrol_yaz

    metin = kontrol_yaz(kontrol_et(internet=False))
    assert "Python" in metin and "Whisper" in metin


def test_metin_komutu(capsys):
    from turkce_duygu.cli import ana

    ana(["metin", "Hiç mutlu değilim."])
    assert "Üzgün" in capsys.readouterr().out


def test_degerlendir_konusmaci_ve_emin_olunan(tmp_path):
    from turkce_duygu.degerlendir import degerlendir, rapor_yaz

    cumle = {"kizgin": "Bıktım artık, yeter!", "mutlu": "Çok mutluyum", "uzgun": "Çok üzgünüm",
             "sakin": "Her şey yolunda"}
    satirlar = []
    for kisi in ("ali", "ayse"):
        for d, c in cumle.items():
            enerjik = d in ("kizgin", "mutlu")
            t = np.arange(SR * 2) / SR
            x = ((0.5 if enerjik else 0.08) * np.sin(2 * np.pi * (220 if enerjik else 140) * t)).astype(np.float32)
            sf.write(tmp_path / f"{kisi}_{d}.wav", x, SR)
            satirlar.append([f"{kisi}_{d}.wav", d, kisi, c])
    with open(tmp_path / "e.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "duygu", "konusmaci", "metin"])
        w.writerows(satirlar)
    rapor = degerlendir(tmp_path / "e.csv")
    assert set(rapor["konusmaci_bazinda"]) == {"ali", "ayse"}
    assert rapor["emin_olunan"]["n"] <= rapor["birlesik"]["n"]
    assert "Karışıklık tablosu" in rapor_yaz(rapor)
