"""Oyunculuk notundan ton etiketi. Etiket = İSTENEN ton (notta yazan), kulakla doğrulanmış duygu DEĞİL."""
import re
TONLAR = ["bagirma", "kesin", "kuru", "sicak", "fisilti", "kirgin", "heyecan", "dramatik"]
ADLAR = dict(bagirma="Bağırma/panik", kesin="Sert/kesin", kuru="Kuru/ciddi", sicak="Sıcak/yumuşak", fisilti="Fısıltı/gizli", kirgin="Kırgın/yorgun", heyecan="Heyecanlı/gururlu", dramatik="Dramatik/şaşkın")
K = {
 "bagirma": r"bağır|yüksek ses|çok yüksek|yüksek ve|panik|çığlık|öfkeli|gürler|dehşet içinde|tizleş|seslenir gibi|kızgın",
 "kesin": r"kesin|sert\b|sertçe|emir|tehdit|tehlikeli|uyarı|kararlı|azarla|itiraz kabul|kestirip|suçlay|şüphe|sorgula|otoriter|dişlerinin arasından|refleks",
 "kuru": r"\bkuru|ciddi|ifadesiz|düz\b|dümdüz|belgesel|spiker|resmi|resmî|umursamaz|kayıtsız|sakin|soğukkanlı|deadpan|alaycı",
 "sicak": r"sıcak|sevgi|şefkat|yumuşak|tatlı|gülümse|içten|sevecen|samimi|nostalji|göz kırp|oyunbaz|duygulu|huzurlu",
 "fisilti": r"fısıl|gizli|gizem|sinsi|alçak ses|sır ver|kısık ses|casus|alçak ve|büyülü|sır anlat|mırıldan",
 "kirgin": r"kırgın|hüzün|ağlamaklı|yıkılmış|sitem|çaresiz|bıkkın|bitkin|yorgun|dertli|hayal kırıklığ|küskün|teslim olmuş|yenilmiş|yenilgi|haksızlığa|yas tutar|utan|sızlan|acıyla|isyan|mızmız",
 "heyecan": r"heyecan|gurur|neşe|coşku|sevinç|hayranlık|zafer|keyif|epik|enerjik|kendinden (çok )?emin|umutl|meydan oku|merakla|kahraman|hazine|övün|sırıt|canlan",
 "dramatik": r"dramatik|savaş|felaket|gerilim|korku film|fragman|şaşkın|şaşır|şok|dehşet|inanama|hayret|dedektif|polis|maç |aksiyon|operasyon|bomba|cephede|telaş|cinayet|soygun|donmuş",
}
ORTAK = [r"^Tempolu ve enerjik oku;.*?telaffuz et\.", r"^Telaşlı bir okul sabahı:.*?telaffuz et\.?", r"Videonun ilk saniyesi:?", r"İlk saniye:?", r"Bu repli(ği|kte) \w+ yaşında bir erkek çocuğu gibi (söyle|konuş):[^.]*\."]
def temizle(n):
    for o in ORTAK: n = re.sub(o, " ", n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip()
def ton(n):
    """(ana ton, ikinci ton). Önce geçen ton ana ton: repliğin büyük kısmı onunla okunur. Tırnak içi (replik sözleri) sayılmaz."""
    s = re.sub(r"['\"‘“][^'\"’”]{2,60}['\"’”]", " ", temizle(n)).replace("İ", "i").lower()
    b = sorted((m.start(), t) for t, k in K.items() for m in [re.search(k, s)] if m)
    return (b[0][1], b[1][1] if len(b) > 1 else None) if b else (None, None)
