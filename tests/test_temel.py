"""İnternet gerektirmeyen temel testler.  Çalıştırma:  pytest -q"""

import numpy as np
import pytest

from turkce_duygu.prozodi import hece_say, prozodi_cikar, ozellik_vektoru
from turkce_duygu.ses import sabit_pencereler
from turkce_duygu.veri import bol, Ornek

SR = 16_000


def _ton(f0=150.0, sure=1.5, genlik=0.3):
    t = np.arange(int(SR * sure)) / SR
    return (genlik * np.sin(2 * np.pi * f0 * t)).astype(np.float32)


def test_hece_sayisi_turkce_unlulerden():
    assert hece_say("Bugün çok güzel bir gün") == 7
    assert hece_say("İstanbul'a gidiyoruz") == 8


def test_perde_dogru_olculuyor():
    p = prozodi_cikar(_ton(200.0))
    assert p.perde_hz == pytest.approx(200.0, rel=0.03)


def test_yuksek_ses_daha_yuksek_db():
    assert prozodi_cikar(_ton(genlik=0.5)).siddet_db > prozodi_cikar(_ton(genlik=0.05)).siddet_db + 15


def test_duraklama_bulunuyor():
    ses = np.concatenate([_ton(sure=0.6), np.zeros(SR // 2, dtype=np.float32), _ton(sure=0.6)])
    p = prozodi_cikar(ses)
    assert p.duraklama_sayisi == 1
    assert 0.2 < p.duraklama_orani < 0.4


def test_ozellik_vektoru_sabit_uzunlukta():
    assert ozellik_vektoru(_ton(sure=1.0)).shape == ozellik_vektoru(_ton(sure=3.0)).shape


def test_pencereler():
    assert sabit_pencereler(9.5, 4.0) == [(0.0, 4.0), (4.0, 8.0), (8.0, 9.5)]
    assert sabit_pencereler(8.5, 4.0) == [(0.0, 4.0), (4.0, 8.5)]  # 0.5 sn artık birleşir


def test_konusmaciya_gore_bolme_ortusmez():
    ornekler = [Ornek(None, d, f"k{k}") for k in range(5) for d in ("mutlu", "uzgun") for _ in range(3)]
    egitim, test, _ = bol(ornekler, 0.2)
    assert not ({o.konusmaci for o in egitim} & {o.konusmaci for o in test})
