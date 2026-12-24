"""Proje genelinde kullanılan sabitler."""

from __future__ import annotations

ORNEKLEME_HIZI = 16_000  # Tüm modeller 16 kHz mono ses bekler.
VARSAYILAN_DIL = "tr"

# İlk sürümde TurEV-DB ile uyumlu 4 temel duygu. Veri seti büyüdükçe genişletilebilir.
DUYGULAR = ["kizgin", "sakin", "mutlu", "uzgun"]

# Ekranda gösterilecek Türkçe adlar.
DUYGU_ADLARI = {
    "kizgin": "Kızgın",
    "sakin": "Sakin",
    "mutlu": "Mutlu",
    "uzgun": "Üzgün",
    "notr": "Nötr",
    "korku": "Korkmuş",
    "saskin": "Şaşkın",
    "igrenme": "İğrenmiş",
}

# Başka veri setlerindeki etiketleri bu projenin etiketlerine eşlemek için.
ETIKET_ESLEME = {
    "angry": "kizgin", "anger": "kizgin", "ang": "kizgin", "kizgin": "kizgin", "öfke": "kizgin",
    "calm": "sakin", "sakin": "sakin",
    "neutral": "notr", "neu": "notr", "notr": "notr", "nötr": "notr",
    "happy": "mutlu", "joy": "mutlu", "hap": "mutlu", "mutlu": "mutlu", "sevinç": "mutlu",
    "sad": "uzgun", "sadness": "uzgun", "uzgun": "uzgun", "üzgün": "uzgun",
    "fear": "korku", "fearful": "korku", "korku": "korku",
    "surprise": "saskin", "surprised": "saskin", "saskin": "saskin",
    "disgust": "igrenme", "disgusted": "igrenme",
    # Türkçe metin modellerinde sık görülen adlar
    "mutluluk": "mutlu", "neşe": "mutlu", "sevgi": "sevgi", "love": "sevgi",
    "üzüntü": "uzgun", "hüzün": "uzgun", "kızgınlık": "kizgin", "korkmuş": "korku",
    "şaşkınlık": "saskin", "şaşırma": "saskin", "tiksinti": "igrenme", "iğrenme": "igrenme",
    # IEMOCAP ve benzeri İngilizce ses veri setleri
    "exc": "mutlu", "excited": "mutlu", "excitement": "mutlu", "fru": "kizgin", "frustrated": "kizgin",
    "frustration": "kizgin", "annoyance": "kizgin", "neutrality": "notr",
}


def etiket_cevir(etiket: str) -> str | None:
    """Yazılan duygu adını projenin etiketine çevirir; tanınmıyorsa None döner.

    Türkçe büyük/küçük harf (İ→i, I→ı) ve Türkçe harfsiz yazım ("kizgin") farkı önemsizdir:
    "Kızgın", "KIZGIN", "kizgin" ve "SAKİN" doğru etikete gider.
    """
    ham = str(etiket).strip()
    for aday in (ham.lower(), ham.replace("İ", "i").replace("I", "ı").lower()):
        if aday in ETIKET_ESLEME:
            return ETIKET_ESLEME[aday]
    return _SADE_ESLEME.get(_sadelestir(ham))


def _sadelestir(s: str) -> str:
    return s.replace("İ", "i").lower().translate(str.maketrans("ıöüşçğ", "iousc" + "g"))


_SADE_ESLEME = {_sadelestir(k): v for k, v in ETIKET_ESLEME.items()}

# Başka etiketleri bu aracın 4 temel duygusuna indirgeme kuralı.
# Nötr ses ya da metin "sakin" sayılır. Korku olumsuz bir duygu olduğu için "üzgün"e,
# iğrenme "kızgın"a, sevgi "mutlu"ya eklenir. Şaşkınlığın olumlu mu olumsuz mu olduğu
# belli olmadığı için 4 duyguya katılmaz (çıktıda ayrıca görünür).
DORT_DUYGUYA = {
    "kizgin": "kizgin", "sakin": "sakin", "mutlu": "mutlu", "uzgun": "uzgun",
    "notr": "sakin", "korku": "uzgun", "igrenme": "kizgin", "sevgi": "mutlu",
}

# Russell'ın duygu çemberi: her duygunun "değerlik" (olumlu +1 / olumsuz -1) ve
# "uyarılmışlık" (enerjik +1 / durgun -1) konumu. 4 temel duygu bu çemberin 4 çeyreğidir:
#   kızgın = olumsuz + enerjik, mutlu = olumlu + enerjik,
#   üzgün  = olumsuz + durgun,  sakin = olumlu + durgun.
DUYGU_CEMBERI = {
    "kizgin": (-0.7, 0.8), "mutlu": (0.8, 0.6), "uzgun": (-0.7, -0.5), "sakin": (0.4, -0.7),
    "notr": (0.0, -0.4), "korku": (-0.7, 0.7), "igrenme": (-0.7, 0.3), "sevgi": (0.8, 0.2),
    "saskin": (0.1, 0.7),
}

# Varsayılan Whisper modeli. CPU'da "small" iyi bir başlangıç; GPU varsa "large-v3-turbo".
VARSAYILAN_WHISPER = "small"

# Kısa adlar → tam model adları. Lisansları ve uyarıları docs/ARASTIRMA.md'de.
WHISPER_KISAYOLLARI = {
    # Türkçe sesle ince ayarlanmış large-v3-turbo, faster-whisper biçiminde (MIT).
    # Model kartına göre eğitim etiketleri çoğunlukla elle denetlenmemiş ve bu biçimin
    # hata oranı ayrıca ölçülmemiş; kendi kayıtlarınızda "large-v3-turbo" ile karşılaştırın.
    "turkce-turbo": "yusufblbl/faster-whisper-large-v3-turbo-turkish-verasist",
}

# Hazır ses duygu modelleri (eğitim yapmadan kullanmak için). Lisans notları docs/ARASTIRMA.md'de.
SES_MODELI_KISAYOLLARI = {
    # TurEV-DB ile eğitilmiş Türkçe HuBERT (model lisansı Apache-2.0; eğitim verisinin
    # lisansı ticari kullanıma kapalı). 4 etiketi bu aracınkilerle aynı.
    "turev-hubert": "SeaBenSea/hubert-large-turkish-speech-emotion-recognition",
    # İngilizce IEMOCAP ile eğitilmiş genel model (Apache-2.0), Türkçede daha zayıf.
    "superb-er": "superb/wav2vec2-base-superb-er",
}

# Hazır metin duygu modelleri.
METIN_MODELI_KISAYOLLARI = {
    # Çok dilli, Türkçeyi de bilen "sıfır atış" sınıflandırıcı (MIT). Eğitim gerektirmez.
    "sifir-atis": "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7",
}

# İnce ayar için varsayılan temel model: Türkçe dahil 128 dilde önceden eğitilmiş.
VARSAYILAN_TEMEL_MODEL = "facebook/wav2vec2-xls-r-300m"

# Türkçe ünlüler: Türkçede her hecede tam bir ünlü vardır, bu yüzden hece sayısı = ünlü sayısı.
TURKCE_UNLULER = set("aeıioöuüâîûAEIİOÖUÜÂÎÛ")
