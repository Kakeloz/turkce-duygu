"""Proje genelinde kullanılan sabitler."""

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
}

# Varsayılan Whisper modeli. CPU'da "small" iyi bir başlangıç; GPU varsa "large-v3".
VARSAYILAN_WHISPER = "small"

# İnce ayar için varsayılan temel model: Türkçe dahil 128 dilde önceden eğitilmiş.
VARSAYILAN_TEMEL_MODEL = "facebook/wav2vec2-xls-r-300m"

# Türkçe ünlüler: Türkçede her hecede tam bir ünlü vardır, bu yüzden hece sayısı = ünlü sayısı.
TURKCE_UNLULER = set("aeıioöuüâîûAEIİOÖUÜÂÎÛ")
