"""Etiket okuma, konuşmacıya göre bölme, klip kesme ve veri denetimi testleri (internetsiz)."""

import subprocess
from collections import Counter

import numpy as np
import pytest
import soundfile as sf

from turkce_duygu.cli import ana
from turkce_duygu.sabitler import etiket_cevir
from turkce_duygu.ses import ffmpeg_bul, ses_yukle
from turkce_duygu.veri import Ornek, bol, manifest_oku
from turkce_duygu.veri_hazirla import klipleri_kes, veri_kontrol, zaman_oku

SR = 16_000


def _ton(f0, sure, genlik=0.3):
    return (genlik * np.sin(2 * np.pi * f0 * np.arange(int(SR * sure)) / SR)).astype(np.float32)


@pytest.mark.parametrize("yazilan, beklenen", [
    ("kızgın", "kizgin"), ("Kızgın", "kizgin"), ("KIZGIN", "kizgin"), ("kizgin", "kizgin"), ("Öfke", "kizgin"),
    ("SAKİN", "sakin"), ("Sakin ", "sakin"), ("ÜZGÜN", "uzgun"), ("uzuntu", "uzgun"), ("MUTLU", "mutlu"),
    ("şaşkın", "saskin"), ("Angry", "kizgin"), ("DISGUST", "igrenme"), ("kızgn", None), ("", None),
])
def test_etiket_yazimlari(yazilan, beklenen):
    assert etiket_cevir(yazilan) == beklenen


@pytest.mark.parametrize("kodlama", ["utf-8-sig", "cp1254"])
def test_turkce_excel_csvsi_okunur(tmp_path, kodlama):
    sf.write(tmp_path / "a.wav", _ton(200, 1), SR)
    (tmp_path / "e.csv").write_bytes("dosya;duygu;konusmaci\r\na.wav;Kızgın;Ayşe\r\n;;\r\n".encode(kodlama))
    (o,) = manifest_oku(tmp_path / "e.csv")
    assert (o.duygu, o.konusmaci) == ("kizgin", "Ayşe")


def test_yanlis_etiket_satiriyla_bildirilir(tmp_path):
    (tmp_path / "e.csv").write_text("dosya,duygu\na.wav,mutlu\nb.wav,kızgn\n", encoding="utf-8")
    with pytest.raises(ValueError, match='satır 3: "kızgn"'):
        manifest_oku(tmp_path / "e.csv")


@pytest.mark.parametrize("tohum", range(10))
def test_bolmede_her_duygu_iki_tarafta_da_var(tohum):
    # Öfke 10 kişiden sadece 3'ünde var: düz rastgele seçim testte çoğu zaman öfkesiz kalır.
    ornekler = [Ornek(None, d, f"k{k}") for k in range(10) for d in ("mutlu", "uzgun") + (("kizgin",) if k < 3 else ())]
    egitim, test, _ = bol(ornekler, 0.2, tohum)
    assert set(Counter(o.duygu for o in egitim)) == set(Counter(o.duygu for o in test)) == {"mutlu", "uzgun", "kizgin"}
    assert not {o.konusmaci for o in egitim} & {o.konusmaci for o in test}


def test_zaman_bicimleri():
    assert [zaman_oku(z) for z in ("725.5", "12:05,5", "1:03:20")] == [725.5, 725.5, 3800.0]
    for bozuk in ("", "12.05.3", "on iki", "-5"):
        with pytest.raises(ValueError):
            zaman_oku(bozuk)


def test_videodan_dogru_aralik_kesilir(tmp_path):
    if not ffmpeg_bul():
        pytest.skip("ffmpeg yok")
    # 0-4 sn 200 Hz, 4-8 sn 400 Hz, 8-10 sn sessiz
    sf.write(tmp_path / "ham.wav", np.concatenate([_ton(200, 4), _ton(400, 4), np.zeros(2 * SR, np.float32)]), SR)
    subprocess.run([ffmpeg_bul(), "-loglevel", "error", "-f", "lavfi", "-i", "color=s=64x64:d=10", "-i",
                    str(tmp_path / "ham.wav"), "-shortest", str(tmp_path / "bolum 1.mp4")], check=True)
    (tmp_path / "liste.csv").write_text(
        "video;baslangic;bitis;duygu;konusmaci;metin\nbolum 1.mp4;0:01;0:03;sakin;a;Merhaba\n"
        "bolum 1.mp4;5;7,5;kızgın;b;\nbolum 1.mp4;8,2;9,8;mutlu;a;\nbolum 1.mp4;7;5;mutlu;a;\nyok.mp4;1;3;mutlu;a;\n",
        encoding="utf-8")
    r = klipleri_kes(tmp_path / "liste.csv", tmp_path / "veri")
    assert r["yazilan"] == 2
    assert [a.split(":")[0] for a in r["atlanan"]] == ["satır 4", "satır 5", "satır 6"]
    klipler = manifest_oku(r["csv"])
    assert [(o.duygu, o.konusmaci, o.metin) for o in klipler] == [("sakin", "a", "Merhaba"), ("kizgin", "b", None)]
    for o, hz, sn in zip(klipler, (200, 400), (2.0, 2.5)):
        ses = ses_yukle(o.dosya)
        assert len(ses) / SR == pytest.approx(sn, abs=0.05)
        assert np.abs(np.fft.rfft(ses)).argmax() * SR / len(ses) == pytest.approx(hz, abs=3)


def test_veri_kontrol_sorunlari_bulur(tmp_path, capsys):
    for ad, f0, sn in (("a", 200, 2), ("b", 200, 2), ("c", 300, 0.4), ("d", 250, 15)):
        sf.write(tmp_path / f"{ad}.wav", _ton(f0, sn), SR)
    (tmp_path / "e.csv").write_text("dosya,duygu,konusmaci\na.wav,mutlu,x\nb.wav,mutlu,y\nc.wav,üzgün,x\nd.wav,mutlu,z\n",
                                    encoding="utf-8")
    metin = "\n".join(veri_kontrol(tmp_path / "e.csv")["uyarilar"])
    for beklenen in ("b.wav: a.wav ile aynı ses", "c.wav: çok kısa", "d.wav: uzun", 'sadece "x" tarafından'):
        assert beklenen in metin
    ana(["veri-kontrol", str(tmp_path / "e.csv")])
    assert "4 klip" in capsys.readouterr().out


def test_muzik_ayirma_klipleri_karistirmaz(tmp_path, monkeypatch):
    from turkce_duygu import ses_ayirma, veri_hazirla

    cagri = []
    monkeypatch.setattr(ses_ayirma, "vokal_ayir", lambda ses, cihaz=None: cagri.append(len(ses)) or ses * 0.5)
    sesler = [_ton(200 + 50 * i, 1 + i) for i in range(4)]
    yollar = [tmp_path / f"{i}.wav" for i in range(4)]
    for y, s in zip(yollar, sesler):
        sf.write(y, s, SR)
    veri_hazirla._muzigi_ayikla(yollar, None, en_uzun_sn=4)
    assert len(cagri) == 2  # 1+2+3 sn birlikte, 4 sn ayrı
    for y, s in zip(yollar, sesler):
        assert np.allclose(ses_yukle(y), s * 0.5, atol=1e-3)
