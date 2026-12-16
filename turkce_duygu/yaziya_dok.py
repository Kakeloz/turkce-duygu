"""Whisper ile konuşmayı yazıya döker (faster-whisper kullanır).

Duygu analizi için yapılan iyileştirmeler:
- Kelime zamanları (word_timestamps): uzun Whisper parçaları duraklama ve cümle sonlarından
  bölünür. Böylece 20 saniyelik bir parçada önce sakin sonra kızgın konuşan biri tek bir
  duyguya sıkıştırılmaz.
- Sessizlik süzgeci (Silero VAD): sadece konuşma olan yerler yazıya dökülür.
- condition_on_previous_text=False: bir yanlış parçanın sonrakilere bulaşması engellenir.
- Uydurma metin temizliği: Whisper sessizlikte ya da müzikte "izlediğiniz için teşekkürler",
  "altyazı ..." gibi eğitim verisindeki video altyazılarından kalma cümleler uydurabilir.
  Barański ve ark. (2025) bu tür cümlelerin bir listeyle ayıklanmasını ve aynı cümlenin
  art arda tekrarının silinmesini öneriyor. Buradaki Türkçe liste o çalışmadaki İngilizce
  bulgulara göre hazırlanmış bir başlangıç listesidir; kendi kayıtlarınızda gördüklerinizi ekleyin.
- Güven bilgisi: her parça için Whisper'ın "burada konuşma yok" olasılığı ve ortalama
  güveni saklanır, şüpheli parçalar işaretlenir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from .sabitler import VARSAYILAN_DIL, VARSAYILAN_WHISPER, WHISPER_KISAYOLLARI


@dataclass
class Kelime:
    baslangic: float
    bitis: float
    metin: str
    olasilik: float = 1.0


@dataclass
class Parca:
    baslangic: float
    bitis: float
    metin: str
    kelimeler: list[Kelime] = field(default_factory=list)
    konusma_yok_olasiligi: float = 0.0
    ortalama_guven: float = 0.0     # Whisper'ın ortalama log-olasılığı (0'a yakın = emin)
    supheli: bool = False
    konusmaci: str | None = None


# Whisper'ın konuşma olmayan yerlerde uydurduğu bilinen kalıplar (küçük harfle, noktalama yok).
UYDURMA_KALIPLAR = [
    "izlediğiniz için teşekkürler", "izlediğiniz için teşekkür ederim", "izlediğiniz için teşekkür ederiz",
    "abone olmayı unutmayın", "abone ol", "kanalıma abone", "beğenmeyi unutmayın",
    "altyazı", "alt yazı", "çeviri ve altyazı", "bir sonraki videoda görüşmek üzere",
    "thank you for watching", "thanks for watching", "subtitles by",
]


def _sade(metin: str) -> str:
    metin = metin.replace("I", "ı").replace("İ", "i").lower()
    return " ".join(re.sub(r"[^\w\s]", " ", metin).split())


def uydurma_mi(metin: str, kalip_listesi: list[str] | None = None) -> bool:
    """Parçanın tamamı bilinen bir uydurma kalıptan mı ibaret?"""
    sade = _sade(metin)
    if not sade:
        return True
    for kalip in kalip_listesi or UYDURMA_KALIPLAR:
        if sade == kalip or (sade.startswith(kalip) and len(sade) <= len(kalip) + 25):
            return True
    return False


def tekrari_temizle(metin: str, en_az_tekrar: int = 3) -> str:
    """Whisper'ın döngüye girip aynı kelime grubunu art arda yazmasını temizler.

    Art arda 3 ve daha fazla tekrar 2'ye indirilir; "evet evet" gibi doğal tekrarlar kalır.
    """
    kelimeler = metin.split()
    for n in range(1, 7):  # 1-6 kelimelik grupları dene
        i = 0
        sonuc = []
        while i < len(kelimeler):
            grup = kelimeler[i:i + n]
            tekrar = 1
            while len(grup) == n and kelimeler[i + tekrar * n:i + (tekrar + 1) * n] == grup:
                tekrar += 1
            if tekrar >= en_az_tekrar:
                sonuc.extend(grup * 2)
                i += tekrar * n
            else:
                sonuc.append(kelimeler[i])
                i += 1
        kelimeler = sonuc
    return " ".join(kelimeler)


def parcalari_bol(parcalar: list[Parca], en_uzun: float = 8.0, en_kisa: float = 1.5) -> list[Parca]:
    """Uzun parçaları kelime zamanlarına göre böler.

    Önce cümle sonlarından (. ! ?) ve uzun duraklamalardan bölünür. Her yeni parça en az
    `en_kisa` saniye olur; duygu çok kısa seste güvenilir ölçülemez.
    """
    sonuc = []
    for p in parcalar:
        if p.bitis - p.baslangic <= en_uzun or len(p.kelimeler) < 4:
            sonuc.append(p)
        else:
            sonuc.extend(_bol(p, p.kelimeler, en_uzun, en_kisa))
    return sonuc


def _bol(asil: Parca, k: list[Kelime], en_uzun, en_kisa) -> list[Parca]:
    if k[-1].bitis - k[0].baslangic <= en_uzun or len(k) < 4:
        return [_parca_yap(asil, k)]
    en_iyi, en_iyi_puan = None, -1.0
    for i in range(1, len(k)):
        sol, sag = k[i - 1].bitis - k[0].baslangic, k[-1].bitis - k[i].baslangic
        if sol < en_kisa or sag < en_kisa:
            continue
        puan = k[i].baslangic - k[i - 1].bitis  # duraklama süresi
        son_harf = k[i - 1].metin.strip()[-1:]
        if son_harf in ".!?":
            puan += 1.0
        elif son_harf in ",;:":
            puan += 0.3
        puan += 0.2 * (1 - abs(sol - sag) / (sol + sag))  # ortaya yakın bölmeyi biraz tercih et
        if puan > en_iyi_puan:
            en_iyi, en_iyi_puan = i, puan
    if en_iyi is None:
        return [_parca_yap(asil, k)]
    return _bol(asil, k[:en_iyi], en_uzun, en_kisa) + _bol(asil, k[en_iyi:], en_uzun, en_kisa)


def _parca_yap(asil: Parca, kelimeler: list[Kelime]) -> Parca:
    return Parca(
        baslangic=round(kelimeler[0].baslangic, 2),
        bitis=round(kelimeler[-1].bitis, 2),
        metin=" ".join(w.metin.strip() for w in kelimeler).strip(),
        kelimeler=kelimeler,
        konusma_yok_olasiligi=asil.konusma_yok_olasiligi,
        ortalama_guven=asil.ortalama_guven,
        supheli=asil.supheli,
        konusmaci=asil.konusmaci,
    )


def whisper_parcalarini_cevir(ham_parcalar, uydurma_kaliplari=None) -> list[Parca]:
    """faster-whisper çıktısını süzüp Parca listesine çevirir."""
    sonuc = []
    for s in ham_parcalar:
        metin = tekrari_temizle(s.text.strip())
        if not metin or uydurma_mi(metin, uydurma_kaliplari):
            continue
        kelimeler = [Kelime(w.start, w.end, w.word.strip(), getattr(w, "probability", 1.0))
                     for w in (s.words or []) if w.word.strip()]
        supheli = (s.no_speech_prob > 0.6 and s.avg_logprob < -1.0) or s.compression_ratio > 2.4
        sonuc.append(Parca(round(s.start, 2), round(s.end, 2), metin, kelimeler,
                           round(float(s.no_speech_prob), 3), round(float(s.avg_logprob), 3), supheli))
    return sonuc


def model_adi_coz(ad: str) -> str:
    return WHISPER_KISAYOLLARI.get(ad, ad)


def yaziya_dok(ses: np.ndarray, model_adi: str = VARSAYILAN_WHISPER, dil: str = VARSAYILAN_DIL,
               cihaz: str = "auto", en_uzun_parca: float = 8.0, ipucu: str | None = None,
               uydurma_kaliplari: list[str] | None = None) -> list[Parca]:
    """16 kHz mono sesi Whisper ile yazıya döker ve zaman damgalı parçalar döner.

    model_adi: tiny/base/small/medium/large-v3/large-v3-turbo, "turkce-turbo" ya da
    faster-whisper biçiminde (CTranslate2) bir Hugging Face modeli / klasörü.
    ipucu: Whisper'a verilen başlangıç metni (ör. özel isimler); yazımı iyileştirebilir.
    İlk çalıştırmada model Hugging Face'ten indirilir (small ≈ 500 MB, turbo ≈ 1.6 GB).
    """
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("faster-whisper kurulu değil: pip install faster-whisper") from e

    if cihaz == "auto":
        try:
            import torch

            cihaz = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:  # pragma: no cover
            cihaz = "cpu"
    hesap = "int8" if cihaz == "cpu" else "float16"
    model = WhisperModel(model_adi_coz(model_adi), device=cihaz, compute_type=hesap)
    ham, _bilgi = model.transcribe(
        ses, language=dil, beam_size=5,
        vad_filter=True, vad_parameters={"min_silence_duration_ms": 500},
        word_timestamps=True,
        condition_on_previous_text=False,
        hallucination_silence_threshold=2.0,
        initial_prompt=ipucu,
    )
    parcalar = whisper_parcalarini_cevir(list(ham), uydurma_kaliplari)
    return parcalari_bol(parcalar, en_uzun=en_uzun_parca)
