"""Whisper'ın yazıya döktüğü kelimelerden duygu tahmini.

Neden gerekli: araştırmalar, sesin tonunun en çok "enerjiyi" (heyecanlı mı, durgun mu) iyi
gösterdiğini, duygunun olumlu mu olumsuz mu olduğunu ise kelimelerin daha iyi gösterdiğini
buluyor. Kızgın ve sevinçli bir ses ikisi de yüksek ve hızlı olabilir; ayrımı çoğu zaman
söylenen sözler yapar. Bu yüzden araç ses tonunu ve kelimeleri ayrı ayrı okuyup birleştirir.

Metin modelleri:
- "sozluk" (varsayılan): bu projenin Türkçe duygu sözlüğü ve dil kuralları. İnternet
  gerektirmez. Şunları bilir:
    * 8 duygu: öfke, sevinç, üzüntü, sakinlik, korku, iğrenme, sevgi, şaşkınlık
      (sonuçta 4 temel duyguya indirgenir) ve genel olumlu/olumsuz kelimeler,
    * deyimler: "tepem attı", "kalbimi kırdın", "havalara uçtum", "ödüm koptu"...,
    * olumsuzluk: "-me/-ma" eki ("sevmiyorum"), "-sız/-siz" eki ("huzursuz"),
      "değil", "yok", "olmadı", "hissetmiyorum", "hiç",
    * pekiştirme ("çok", "aşırı") ve azaltma ("biraz"), uzatılmış harfler ("çoook"),
    * soru ("mutlu musun?" kişinin kendi duygusu değildir), sitem ("yine mi?", "neden hep"),
    * "ama/fakat"tan sonraki kısmın daha ağır basması,
    * "mutluluktan ağladım" gibi sebep bildiren yapılar,
    * basit ironi: övgü sözü + olumsuz bir olay ("Harika ya, yine otobüsü kaçırdım"),
    * ünlem ve emoji.
  Bağlamı ve ince ironiyi anlamaz; sözlükte olmayan kelimeleri bilmez.
- "sifir-atis": çok dilli mDeBERTa modeli (MIT lisansı) + sözlük birlikte. İlk kullanımda
  Hugging Face'ten yaklaşık 1 GB indirir; indirilemezse sözlükle devam edilir.
- Herhangi bir Hugging Face metin sınıflandırma modeli (+ sözlük). Lisansını kendiniz kontrol edin.
"""

from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, field

import numpy as np

from .sabitler import DORT_DUYGUYA, DUYGU_CEMBERI, ETIKET_ESLEME, METIN_MODELI_KISAYOLLARI

DUYGULAR4 = ["kizgin", "sakin", "mutlu", "uzgun"]

# İnce duyguların ekranda görünen adları
INCE_ADLAR = {
    "kizgin": "öfke", "mutlu": "sevinç", "uzgun": "üzüntü", "sakin": "sakinlik", "korku": "korku",
    "igrenme": "iğrenme", "sevgi": "sevgi", "saskin": "şaşkınlık", "olumlu": "olumlu",
    "olumsuz": "olumsuz", "olay": "olumsuz olay",
}
GRUP_ADLARI = {"olumlu": "olumlu (mutlu ya da sakin)", "olumsuz": "olumsuz (kızgın ya da üzgün)",
               "notr": "nötr", "yok": "duygu ipucu yok"}

# Her ince duygunun 4 temel duyguya nasıl dağıldığı
_DAGILIM = {
    "kizgin": {"kizgin": 1.0}, "mutlu": {"mutlu": 1.0}, "uzgun": {"uzgun": 1.0}, "sakin": {"sakin": 1.0},
    "korku": {"uzgun": 0.6, "kizgin": 0.4}, "igrenme": {"kizgin": 0.8, "uzgun": 0.2},
    "sevgi": {"mutlu": 0.8, "sakin": 0.2}, "saskin": {},
    "olumlu": {"mutlu": 0.5, "sakin": 0.5}, "olumsuz": {"kizgin": 0.5, "uzgun": 0.5},
    "olay": {"kizgin": 0.5, "uzgun": 0.5},
}
_OZGUL = {"kizgin", "mutlu", "uzgun", "sakin", "korku", "igrenme", "sevgi"}
_YUKSEK_ENERJI = {"kizgin", "mutlu", "korku", "saskin"}
_OLUMLU_ETIKETLER = {"mutlu", "sevgi", "sakin", "olumlu"}
_OLUMSUZ_ETIKETLER = {"kizgin", "uzgun", "korku", "igrenme", "olumsuz", "olay"}


@dataclass
class MetinSonucu:
    """Bir metin parçasından çıkan duygu bilgisi.

    olasiliklar: 4 duygu üzerinde olasılık; belirli bir duygu ipucu yoksa None.
    degerlik: -1 (çok olumsuz) ile +1 (çok olumlu) arası; hiç ipucu yoksa None.
    ipuclari: kararı etkileyen ifadeler ve rolleri (açıklama için).
    etiket: tek kelimelik sonuç: 4 duygudan biri, "olumlu", "olumsuz", "notr" ya da "yok".
    ince: ince duyguların ağırlıkları (ör. {"korku": 2.0}).
    aciklama: insanın okuyacağı Türkçe gerekçe.
    ironi: ironi şüphesi var mı.
    """

    olasiliklar: dict[str, float] | None
    degerlik: float | None
    ipuclari: list[str] = field(default_factory=list)
    etiket: str = "yok"
    ince: dict[str, float] = field(default_factory=dict)
    aciklama: str = ""
    ironi: bool = False


def turkce_kucuk(metin: str) -> str:
    """Türkçeye uygun küçük harf: I → ı, İ → i."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def _normallestir(metin: str) -> str:
    metin = turkce_kucuk(metin or "").replace("’", "'").replace("‘", "'")
    for a, b in (("â", "a"), ("î", "i"), ("û", "u")):
        metin = metin.replace(a, b)
    return metin


def kelimelere_ayir(metin: str) -> list[str]:
    """Küçük harfe çevirip kelimelere böler; kesme işaretinden sonraki eki atar ("Ali'ye" → "ali")."""
    return [t for t, _ in _belirtecler(metin) if t != _SINIR]


_SINIR = "|"  # virgül, nokta gibi cümle içi sınırlar: olumsuzluk ve deyimler bunu aşmaz


def _belirtecler(metin: str) -> list[tuple[str, bool]]:
    """(kelime, harf uzatılmış mı) listesi. "çoook" → ("çok", True). Noktalama "|" olur."""
    sonuc = []
    for k in re.findall(r"[a-zçğıöşü']+|[,.;:!?…]+", _normallestir(metin)):
        if not k[0].isalpha() and k[0] != "'":
            if sonuc and sonuc[-1][0] != _SINIR:
                sonuc.append((_SINIR, False))
            continue
        k = k.split("'")[0]
        if not k:
            continue
        kisa = re.sub(r"(.)\1{2,}", r"\1", k)
        sonuc.append((kisa, kisa != k))
    return sonuc


# ---------------------------------------------------------------------------
# 1) Sözlük
# ---------------------------------------------------------------------------
# Yazım kuralları:
#   "kök*"      bu kökle başlayan her kelime ("sinirlen*" → sinirlendim, sinirleniyor...)
#   "kelime"    sadece bu kelime
#   "a_b_c"     birden çok kelimelik ifade (deyim); her parça kök* ya da tam kelime olabilir,
#               "?" herhangi bir kelime demektir ("dünyalar*_?_ol*" → "dünyalar benim oldu")
#   sonda "~"   ifadenin içinde zaten olumsuzluk var, ekten ters çevirme ("kimse_aramadı~")
#   sonda "!"   bu biçim duygunun olumsuzudur ("kızmıyorum!" = öfke YOK)
# Başka anlamlı kelimelerle karışabilecek kısa kökler (ör. "kız", "gül", "sev", "öd")
# bilerek tam kelime ya da deyim içinde yazıldı.
_SOZLUK_HAM = {
    "kizgin": {
        2.0: "sinirlen* sinirli* sinirden sinirim* sinirimi sinirlerim* sinir*_bozucu* sinir*_boz* "
             "sinir*_tepe* sinir*_zıpla* öfke* öfkelen* kızgın* kızdım kızdın kızdı kızdık kızdınız "
             "kızıyorum kızıyor kızacağım kızdır* nefret* defol* kahrolsun lanet* kudur* hiddet* "
             "gerizekalı* şerefsiz* haysiyetsiz* terbiyesiz* küstah* utanmaz* tepe*_at* canıma_tak* "
             "tak_et* sabr*_taş* sabr*_kalma* deli*_et* deli*_ed* deliye_dön* çileden_çık* "
             "kan*_beyn*_sıçra* gıcık* kes_sesini kapa_çeneni siktir* hassiktir* kavga* hakaret*",
        1.5: "bıktım bıktın bıktık bıkkın* usandım usandık illallah gına_geldi yeter rezalet* aptal* "
             "salak* ahmak* beyinsiz* sus susun sustur* bağırma* bağırıyor* bağırdı* bağırır* "
             "haksızlık* ayıp* kabul_edilemez çıldır* delir* kafayı_y* katlanamıyorum dayanamıyorum "
             "tahammül*_edemiyorum~ isyan* kahretsin hay_aksi hay_allah yuh saygısız* yalancı* "
             "sinir*_ol* ulan pes_doğrusu",
        1.0: "saçma* saçmalık* beter* kahır* of off ofla* ne_biçim tövbe* yine_mi gene_mi neden_hep "
             "niye_hep niçin_hep hep_aynı her_seferinde kaç_kere kaç_kez bir_daha_asla dalga_geç* "
             "kıskan* tartış* inatçı* oh_olsun umursamıyor*",
        0.0: "kızmıyorum! kızmadım! kızma! kızmayın! kızmıyor! kızmadı! kızmam! kızmaz!",
    },
    "mutlu": {
        2.0: "mutlu* sevin* harika* mükemmel* şahane* muhteşem* bayıldım bayılıyorum bayılırım "
             "yaşasın oley yihu kahkaha* eğlen* neşe* neşeli* heyecanlı* havalara_uç* ağz*_kulak* "
             "dünyalar*_?_ol* iç*_içime_sığ*~ göbek_at* coşku* coştu* gurur*",
        1.5: "süper* müthiş* keyif* keyf*_yerinde keyifli* güldüm gülüyorum gülüyor güldük gülümse* "
             "bravo aferin tebrik* kazandık kazandım kazandın başardık başardım başardın başardı müjde* "
             "çok_güzel ne_güzel çok_iyi ellerine_sağlık eline_sağlık ellerinize_sağlık gözün*_aydın "
             "gözünüz_aydın sevindir* moral*_yerinde iyi_ki çok_şükür memnun* hoşnut* hoşuma_git* "
             "eğlenceli* kutla*",
        1.0: "güzel* hoş teşekkür* sağol* sağ_ol* sağolun helal_olsun helal şükür* hamdolsun "
             "enfes* nefis* lezzetli* beğen* sevimli* minnettar* sürpriz* harikulade* şanslı*",
        0.7: "tatlı* şirin*",
    },
    "sevgi": {
        2.0: "seviyorum seviyor* sevdim sevdi* severim aşık* aşkım aşkı* sevgi* canımsın bitanem",
        1.0: "kıyamam öpüyorum özen*",
        0.0: "sevmiyorum! sevmedim! sevmem! sevmez! sevmiyor! sevmiyordum!",
    },
    "uzgun": {
        2.0: "üzgün* üzüldüm üzülüyorum üzücü* üzüntü* ağladım ağlıyorum ağlıyor ağla* gözyaş* keder* "
             "hüzün* hüzünlü* hüzünlen* mutsuz* çaresiz* umutsuz* perişan* vefat* öldü ölüm* yas yasta "
             "kalb*_kır* kalb*_kırıl* yüre*_parçalan* yüre*_yan* iç*_burkul* iç*_acı* iç*_kan* "
             "boğaz*_düğümlen* göz*_dol* göz*_yaşar* yıkıldım yıkıldık yıkılmış* depresyon* depresif* "
             "kahroldum kahrolduk acı_çek* yapayalnız* moral*_bozuk* moral*_sıfır moral*_bozul* "
             "moral*_düş* dünya*_başıma_yıkıl*",
        1.5: "kırıldım kırıldık kırgın* yalnızım yalnızız yalnızlık* yalnız_kal* kimse*_yok "
             "kimse*_aramadı~ kimse*_aramıyor~ kaybettim kaybettik kaybetti pişman* maalesef yazık "
             "keşke özledim özlüyorum özledik özlem* dertli* zavallı* elveda yalvar* hayal_kırıklığı* "
             "rezil_ol* utandım utanıyorum mahcup* sıkkın* can*_sık* bunal* mahvol* hasret* "
             "anlam*_kalmadı~ yetim* öksüz*",
        1.0: "yorgun* bitkin* acı acıyor* dert* üzül* zor_gün* zor_dönem* sıkıldım sıkılıyorum vah "
             "tüh ağır_geliyor* iç*_boş* veda*",
        0.7: "ah",
    },
    "sakin": {
        1.5: "sakin* huzur* huzurlu* rahatladım rahatla* dingin* sakinleş* merak_etme* endişelenme* "
             "sorun_yok problem_yok sıkıntı_yok her_şey_yolunda* kafa*_rahat* iç*_rahat* kafa*_dinl* "
             "kontrol_altında oh_be dert_etme*~ dinlen*",
        1.0: "yolunda* boş_ver* takma_kafana rahatım rahatız düzel* hallederiz hallet* hallede*",
        0.7: "rahat idare_eder geçer geçecek olur_öyle",
        0.5: "tamam peki olur anladım normal",
    },
    "korku": {
        2.0: "korktum korkuyorum korkuyor korkunç* kork* endişe* kaygı* panik* tedirgin* dehşet* "
             "öd*_kop* öd*_patla* tüy*_diken* kalbim_ağzımda imdat",
        1.5: "huzursuz* gergin* stres* ürper* ürktüm eyvah",
        1.0: "titri* aman_allah*",
    },
    "igrenme": {
        2.0: "iğrenç* tiksin* iğren* mide*_bulan*",
        1.5: "leş* ıyy ıyk iyy kokuşmuş*",
        1.0: "pis*",
    },
    "saskin": {
        1.5: "şaşırdım şaşırdık şaşkın* şok* inanamıyorum inanılmaz vay vay_be vay_canına hadi_be "
             "yok_artık hayret* ne_diyorsun",
    },
    "olumsuz": {
        1.5: "boktan berbat*",
        1.0: "kötü* felaket* fena sorun* problem* rahatsız* zor zorlu* zorluk* yanlış* istemiyorum "
             "bela* sıkıntı* kriz* ters_git* yalan*",
        0.8: "baş*_gel*",
    },
    "olay": {
        0.8: "kaçırdım kaçırdık kaçırdı* bozuldu bozul* bozuk geç_kal* iptal* kayboldu kaybol* "
             "çalındı kaza* arıza* ceza* patladı battı batır* düştü düştüm kırıldı kırılmış çöktü "
             "gecik* yandık",
    },
    "olumlu": {
        1.0: "iyi* doğru başarı* umut*",
        0.7: "faydalı* yararlı*",
    },
}

# İronide sık kullanılan övgü sözleri
_OVGU = ("harika", "süper", "mükemmel", "şahane", "muhteşem", "güzel", "ne güzel", "çok güzel",
         "bravo", "aferin", "tebrik", "helal")
_IRONI_IPUCU = {"yine", "gene", "hep", "tabii", "tabi", "zaten"}

_EMOJI = {
    "mutlu": "😀😃😄😁😆😂🤣😊☺😍🥰😘🎉🥳👏👍💪✌",
    "sevgi": "❤💕💖💗💓💞😻",
    "uzgun": "😢😭😞😔☹🙁😿💔😥😪😓",
    "kizgin": "😡😠🤬👿💢🖕😤",
    "korku": "😱😨😰😧😬",
    "sakin": "😌😇🧘🙂",
    "igrenme": "🤢🤮",
    "saskin": "😮😯😲🤯😳",
}

# Kelimeden sonra gelince anlamı ters çeviren sözcükler
_OLUMSUZLUK = {"değil", "değilim", "değilsin", "değiliz", "değilsiniz", "değiller", "değildi", "değildim",
               "değildik", "yok", "olmadı", "olmaz", "olmuyor", "olamaz"}
# Bir sonraki duygu kelimesini güçlendiren / zayıflatan sözcükler
_PEKISTIRME = {"çok": 1.5, "aşırı": 1.6, "fazla": 1.3, "gerçekten": 1.4, "cidden": 1.4, "resmen": 1.4,
               "inanılmaz": 1.6, "acayip": 1.5, "müthiş": 1.5, "son": 1.3, "derece": 1.3, "gayet": 1.3,
               "epey": 1.3, "baya": 1.3, "bayağı": 1.3, "fena": 1.4, "en": 1.3, "öyle": 1.2, "o": 1.0,
               "kadar": 1.2, "ne": 1.0, "çok çok": 1.8, "en en": 1.5, "tam": 1.1}
_AZALTMA = {"biraz": 0.6, "birazcık": 0.5, "azıcık": 0.5, "hafif": 0.6, "az": 0.7, "pek": 1.0, "sadece": 1.0}
_ARA_KELIME = {"falan", "filan", "pek", "de", "da", "ki", "hiç", "çok", "bile"}
_KARSITLIK = {"ama", "fakat", "ancak", "lakin", "oysa", "halbuki"}

# Ekler (kökten sonra kalan kısım üzerinde)
# -me/-ma olumsuzluğu, yeterlilik (-eme/-ama) dahil: sevmiyorum, üzülmedim, olamadım, edemedim
_EK_OLUMSUZ = re.compile(
    r"^(?:y?[ae])?m(?:[ıiuü]yor|[ae]d[ıiuü]|[ae]z|[ae]m[ıiuü]ş|[ae]y[ae]c|[ae]y[ıi]n|[ae]s[ıi]n|"
    r"[ae]m$|[ae]m[ıi]z$|[ae]$|[ae]d[ae]n$|[ae]y[ae]n)")
_EK_YOKLUK = re.compile(r"^s[ıiuü]z")  # -sız/-siz: huzursuz, neşesiz
_EK_AYRILMA = re.compile(r"(d|t)[ae]n$")  # -dan/-den: mutluluktan, sinirden
# "hissetmiyorum", "olamadım", "edemedim": duygu kelimesinden sonra olumsuz yardımcı fiil
_YARDIMCI_OLUMSUZ = re.compile(r"^(?:ol|hisset|his|et|ed|yap|gel|dur)(?:y?[ae])?m(?:[ıiuü]yor|[ae]d[ıiuü]|[ae]z|[ae]m[ıiuü]ş|[ae]y[ae]c)")
_SORU = re.compile(r"^m[ıiuü](?:s[ıiuü]n(?:[ıiuü]z)?|y[ıiuü][mz]|yd[ıiuü]\w*|ym[ıiuü]ş\w*|d[ıiuü]r|l[ae]r)?$")


@dataclass
class _Desen:
    parcalar: tuple  # ((metin, kok_mu), ...)
    duygu: str
    agirlik: float
    ters_cevirme: bool = True   # "~" yoksa eklerden olumsuzluk aranır
    dogustan_olumsuz: bool = False  # "!" ile işaretli biçimler


def _sozluk_derle():
    desenler = []
    for duygu, kademeler in _SOZLUK_HAM.items():
        for agirlik, girisler in kademeler.items():
            for g in girisler.split():
                g = turkce_kucuk(g)
                ters, dogustan = True, False
                if g.endswith("~"):
                    g, ters = g[:-1], False
                if g.endswith("!"):
                    g, dogustan = g[:-1], True
                parcalar = tuple((p[:-1], True) if p.endswith("*") else (p, False) for p in g.split("_"))
                desenler.append(_Desen(parcalar, duygu, agirlik or 1.5, ters, dogustan))
    # Uzun deyimler ve uzun kökler önce denensin ("rahatsız" > "rahat", "kalbimi kırdın" > "kır")
    desenler.sort(key=lambda d: (-len(d.parcalar), -sum(len(p) for p, _ in d.parcalar)))
    return desenler


_DESENLER = _sozluk_derle()
_ILK_TAM: dict[str, list] = {}
_ILK_KOK: list = []
for _d in _DESENLER:
    _p, _kok = _d.parcalar[0]
    if _p == "?":
        continue
    if _kok:
        _ILK_KOK.append(_d)
    else:
        _ILK_TAM.setdefault(_p, []).append(_d)


def _parca_uyar(parca, kelime: str) -> bool:
    metin, kok = parca
    if metin == "?":
        return True
    return kelime.startswith(metin) if kok else kelime == metin


def _esle(kelimeler: list[str], i: int):
    """i. kelimeden başlayan en uzun sözlük eşleşmesi: (desen, bitiş indeksi) ya da None."""
    k = kelimeler[i]
    adaylar = list(_ILK_TAM.get(k, [])) + [d for d in _ILK_KOK if k.startswith(d.parcalar[0][0])]
    if not adaylar:
        return None
    adaylar.sort(key=lambda d: (-len(d.parcalar), -sum(len(p) for p, _ in d.parcalar)))
    for d in adaylar:
        j = i + 1
        uydu = True
        for parca in d.parcalar[1:]:
            # Deyimin parçaları arasında "çok", "hiç" gibi bir ara kelime olabilir
            if j < len(kelimeler) and not _parca_uyar(parca, kelimeler[j]) and kelimeler[j] in _ARA_KELIME:
                j += 1
            if j < len(kelimeler) and _parca_uyar(parca, kelimeler[j]):
                j += 1
            else:
                uydu = False
                break
        if uydu:
            return d, j
    return None


def _kalan_ek(desen: _Desen, son_kelime: str) -> str:
    metin, kok = desen.parcalar[-1]
    return son_kelime[len(metin):] if kok and metin != "?" else ""


def _degerlik(duygu: str) -> float:
    if duygu == "olumlu":
        return 1.0
    if duygu == "olumsuz":
        return -1.0
    if duygu == "olay":
        return -0.6
    return DUYGU_CEMBERI[duygu][0]


@dataclass
class _Eslesme:
    ifade: str
    duygu: str          # sözlükteki duygu
    hedef: str | None   # olumsuzluk vb. sonrası katkı yaptığı etiket (None: sadece değerlik)
    agirlik: float
    degerlik: float
    baslangic: int
    bitis: int
    notlar: list = field(default_factory=list)
    ovgu: bool = False


def _etiket_sec(olas: dict | None, degerlik: float | None) -> str:
    if olas:
        sirali = sorted(olas.items(), key=lambda x: -x[1])
        (d1, p1), (d2, p2) = sirali[0], sirali[1]
        if p1 - p2 < 0.06:
            g1 = "olumlu" if d1 in ("mutlu", "sakin") else "olumsuz"
            g2 = "olumlu" if d2 in ("mutlu", "sakin") else "olumsuz"
            if g1 == g2:
                return g1
        return d1
    if degerlik is None:
        return "yok"
    return "olumlu" if degerlik > 0.15 else "olumsuz" if degerlik < -0.15 else "notr"


_GECMIS_OLUMSUZ = re.compile(r"m[ae]m[ıiuü]şt[ıiuü]")  # -mamıştım, -memiştik


def _kiyas_yapisi(kelimeler: list[str], i: int, j: int) -> bool:
    """Aynı cümle parçasında önce "bu kadar"/"böyle" gelir ve fiil -mamıştı ile biterse True."""
    bas = i
    while bas > 0 and kelimeler[bas - 1] != _SINIR:
        bas -= 1
    once = kelimeler[bas:i]
    kiyas = any(k in ("böyle", "böylesine", "böylesi", "öylesine") for k in once) or any(
        once[x] == "kadar" and x > 0 and once[x - 1] in ("bu", "o", "şu") for x in range(len(once)))
    if not kiyas:
        return False
    for k in kelimeler[j - 1:j + 2]:
        if k == _SINIR:
            break
        if _GECMIS_OLUMSUZ.search(k):
            return True
    return False


class SozlukMetinModeli:
    """İnternetsiz, kurala dayalı Türkçe duygu sözlüğü."""

    ad = "sozluk"
    EN_AZ_KANIT = 0.6  # toplam ağırlık bundan azsa (ör. sadece bir soru) "ipucu yok" denir

    def tahmin(self, metin: str) -> MetinSonucu:
        belirtec = _belirtecler(metin or "")
        kelimeler = [k for k, _ in belirtec]
        ham = _normallestir(metin or "")
        unlem = ham.count("!")
        retorik = "?!" in ham or "!?" in ham
        karsitlik = [i for i, k in enumerate(kelimeler) if k in _KARSITLIK]

        eslesmeler: list[_Eslesme] = []
        i = 0
        while i < len(kelimeler):
            k = kelimeler[i]
            # Pekiştirme/azaltma kelimesi ve hemen ardından duygu kelimesi geliyorsa, onu çarpan say
            if (k in _PEKISTIRME or k in _AZALTMA) and i + 1 < len(kelimeler) and _esle(kelimeler, i + 1):
                i += 1
                continue
            bulunan = _esle(kelimeler, i)
            if not bulunan:
                i += 1
                continue
            desen, j = bulunan
            ifade = " ".join(kelimeler[i:j])
            agirlik = desen.agirlik
            notlar = []

            # Önceki kelimelerdeki pekiştirme / azaltma
            carpan, geri = 1.0, i - 1
            while geri >= 0 and geri >= i - 2 and (kelimeler[geri] in _PEKISTIRME or kelimeler[geri] in _AZALTMA):
                carpan *= _PEKISTIRME.get(kelimeler[geri], 1.0) * _AZALTMA.get(kelimeler[geri], 1.0)
                geri -= 1
            if carpan > 1.05:
                notlar.append("pekiştirilmiş")
            elif carpan < 0.95:
                notlar.append("hafifletilmiş")
            if any(belirtec[x][1] for x in range(i, j)):
                carpan *= 1.3
                notlar.append("uzatılmış")
            agirlik *= carpan

            # Olumsuzluk
            son = kelimeler[j - 1]
            ek = _kalan_ek(desen, son)
            olumsuz = desen.dogustan_olumsuz
            if desen.ters_cevirme and ek and (_EK_OLUMSUZ.match(ek) or _EK_YOKLUK.match(ek)):
                olumsuz = True
            sonraki = []
            for x in kelimeler[j:j + 3]:
                if x == _SINIR:
                    break
                if x not in ("falan", "filan", "pek", "de", "da"):
                    sonraki.append(x)
            sonraki = sonraki[:2]
            for n, s in enumerate(sonraki):
                if s in _OLUMSUZLUK:
                    soru_sonra = n + 1 < len(sonraki) and _SORU.match(sonraki[n + 1])
                    if not soru_sonra:  # "güzel değil mi?" olumsuz değildir
                        olumsuz = not olumsuz if desen.dogustan_olumsuz else True
                    break
                if _YARDIMCI_OLUMSUZ.match(s):
                    olumsuz = True
                    break
            if (i > 0 and kelimeler[i - 1] == "hiç" and desen.duygu in _OLUMLU_ETIKETLER
                    and not (j < len(kelimeler) and _SORU.match(kelimeler[j]))):
                olumsuz = True

            # "Hiç bu kadar eğlenmemiştim", "Uzun zamandır böyle huzurlu hissetmemiştim":
            # olumsuz ekli -mamıştım yapısı burada "hayatımın en ..." anlamına gelir, ters çevrilmez.
            if olumsuz and not desen.dogustan_olumsuz and _kiyas_yapisi(kelimeler, i, j):
                olumsuz = False
                agirlik *= 1.4
                notlar.append("\"hiç bu kadar\" yapısı")

            duygu = desen.duygu
            deg = _degerlik(duygu)
            hedef: str | None = duygu
            if olumsuz:
                notlar.append("olumsuz")
                agirlik *= 0.7
                if duygu in ("mutlu", "sevgi"):
                    hedef, deg = ("uzgun" if duygu == "mutlu" else "olumsuz"), -0.6
                elif duygu == "olumlu":
                    hedef, deg = "olumsuz", -0.6
                elif duygu == "sakin":
                    hedef, deg = "olumsuz", -0.5
                elif duygu in ("olay", "saskin"):
                    hedef, deg, agirlik = None, 0.0, 0.0
                else:  # olumsuz bir duygunun yokluğu: hafif olumlu, belirli bir duygu değil
                    hedef, deg = None, 0.5

            # Soru: "mutlu musun?" konuşanın kendi duygusu değildir
            if j < len(kelimeler) and _SORU.match(kelimeler[j]) and not retorik:
                agirlik *= 0.25
                notlar.append("soru")

            e = _Eslesme(ifade, duygu, hedef, agirlik, deg, i, j, notlar,
                         ovgu=duygu in ("mutlu", "olumlu") and not olumsuz and ifade.startswith(_OVGU))
            # "mutluluktan ağladım": sebep bildiren ilk duygu baskın
            if eslesmeler:
                onceki = eslesmeler[-1]
                onceki_son = kelimeler[onceki.bitis - 1]
                if (onceki.bitis >= i - 1 and _EK_AYRILMA.search(onceki_son) and onceki.duygu in _OZGUL
                        and onceki.duygu != duygu):
                    e.agirlik *= 0.2
                    e.notlar.append(f"\"{onceki.ifade}\" yüzünden")
            eslesmeler.append(e)
            i = j

        # Emojiler
        for duygu, karakterler in _EMOJI.items():
            adet = sum(ham.count(c) for c in karakterler)
            if adet:
                eslesmeler.append(_Eslesme("emoji", duygu, duygu, 1.5 * min(1.0 + 0.3 * (adet - 1), 1.6),
                                           _degerlik(duygu), len(kelimeler), len(kelimeler)))

        # "ama/fakat"tan sonraki kısım ağır basar
        if karsitlik:
            son_k = karsitlik[-1]
            for e in eslesmeler:
                if e.ifade == "emoji":
                    continue
                if e.bitis <= son_k:
                    e.agirlik *= 0.6
                else:
                    e.agirlik *= 1.4
                    e.notlar.append("\"ama\"dan sonra")

        # Ünlem enerjik duyguları güçlendirir
        if unlem:
            for e in eslesmeler:
                if e.hedef in _YUKSEK_ENERJI:
                    e.agirlik *= 1.2

        # İroni: övgü sözü + olumsuz bir olay ("Harika ya, yine otobüsü kaçırdım")
        ironi = False
        olay_var = any(e.duygu == "olay" and e.hedef for e in eslesmeler)
        olumsuz_var = any(e.hedef in _OLUMSUZ_ETIKETLER for e in eslesmeler)
        ipucu_var = any(k in _IRONI_IPUCU for k in kelimeler)
        if any(e.ovgu for e in eslesmeler) and (olay_var or (ipucu_var and olumsuz_var)):
            ironi = True
            for e in eslesmeler:
                if e.ovgu:
                    e.hedef, e.degerlik = "kizgin", -0.6
                    e.notlar.append("ironi olabilir")

        # Puanları topla
        puan = {d: 0.0 for d in DUYGULAR4}
        ince: dict[str, float] = {}
        deg_toplam, agirlik_toplam, ozgul = 0.0, 0.0, 0.0
        for e in eslesmeler:
            if e.agirlik <= 0:
                continue
            agirlik_toplam += e.agirlik
            deg_toplam += e.degerlik * e.agirlik
            if e.hedef:
                ince[e.hedef] = ince.get(e.hedef, 0.0) + e.agirlik
                for d, oran in _DAGILIM[e.hedef].items():
                    puan[d] += oran * e.agirlik
                if e.hedef in _OZGUL:
                    ozgul += e.agirlik

        ipuclari = [self._ipucu_metni(e) for e in eslesmeler if e.agirlik > 0]
        if agirlik_toplam < self.EN_AZ_KANIT:
            neden = "duygu ipucu yok" + (" (sadece soru)" if any("soru" in e.notlar for e in eslesmeler) else "")
            return MetinSonucu(None, None, [], "yok", {}, neden, False)

        degerlik = float(np.tanh(1.3 * deg_toplam / max(agirlik_toplam, 1.0)))
        olas = None
        if ozgul > 0 and sum(puan.values()) > 0:
            taban = 0.3
            toplam = sum(puan.values()) + taban * len(puan)
            olas = {d: (puan[d] + taban) / toplam for d in DUYGULAR4}
        etiket = _etiket_sec(olas, degerlik)
        aciklama = self._aciklama(etiket, ipuclari, ironi, ince)
        return MetinSonucu(olas, degerlik, ipuclari, etiket, ince, aciklama, ironi)

    @staticmethod
    def _ipucu_metni(e: _Eslesme) -> str:
        if e.ifade == "emoji":
            return f"emoji → {INCE_ADLAR[e.duygu]}"
        rol = INCE_ADLAR.get(e.duygu, e.duygu)
        if e.hedef != e.duygu:
            rol = f"{rol} → {INCE_ADLAR[e.hedef]}" if e.hedef else f"{rol} yok"
        ek = [n for n in e.notlar if n not in ("olumsuz",)]
        if "olumsuz" in e.notlar:
            ek.insert(0, "olumsuzluk")
        return f"\"{e.ifade}\" {rol}" + (f" ({', '.join(ek)})" if ek else "")

    @staticmethod
    def _aciklama(etiket: str, ipuclari: list[str], ironi: bool, ince: dict | None = None) -> str:
        bas = INCE_ADLAR.get(etiket) if etiket in DUYGULAR4 else GRUP_ADLARI.get(etiket, etiket)
        if ince:
            baskin = max(ince, key=ince.get)
            if baskin in ("korku", "igrenme", "sevgi") and etiket != "yok":
                bas = f"{bas}, özellikle {INCE_ADLAR[baskin]}"
        metin = f"{bas}: " + "; ".join(ipuclari[:4])
        if len(ipuclari) > 4:
            metin += f" ve {len(ipuclari) - 4} ipucu daha"
        if ironi and "ironi" not in metin:
            metin += " · ironi olabilir"
        return metin


# ---------------------------------------------------------------------------
# 2) Hugging Face modelleri
# ---------------------------------------------------------------------------
_OLUMLU_ADLAR = {"positive", "pos", "olumlu", "pozitif"}
_OLUMSUZ_ADLAR = {"negative", "neg", "olumsuz", "negatif"}


def etiketleri_birlestir(cikti: list[dict]) -> MetinSonucu:
    """Bir sınıflandırma modelinin [{label, score}, ...] çıktısını bu aracın biçimine çevirir.

    - Duygu etiketleri (anger, joy, öfke, mutluluk...) 4 duyguya indirgenir.
    - Olumlu/olumsuz/nötr modelleri sadece değerlik verir.
    - Tanınmayan etiketler (ör. LABEL_0) yok sayılır.
    """
    dort = {d: 0.0 for d in DUYGULAR4}
    degerlik, tanindi, duygu_var = 0.0, 0.0, False
    for o in cikti:
        ad = turkce_kucuk(str(o["label"])).strip()
        skor = float(o["score"])
        if ad in _OLUMLU_ADLAR:
            degerlik += skor
            tanindi += skor
            continue
        if ad in _OLUMSUZ_ADLAR:
            degerlik -= skor
            tanindi += skor
            continue
        etiket = ETIKET_ESLEME.get(ad, ad)
        if etiket in DUYGU_CEMBERI:
            degerlik += DUYGU_CEMBERI[etiket][0] * skor
            tanindi += skor
            if etiket in DORT_DUYGUYA:
                dort[DORT_DUYGUYA[etiket]] += skor
                duygu_var = True
        elif ad in ("neutral", "nötr", "notr"):
            tanindi += skor
    if tanindi == 0:
        return MetinSonucu(None, None, [])
    olas = None
    if duygu_var:
        t = sum(dort.values())
        olas = {d: v / t for d, v in dort.items()}
    return MetinSonucu(olas, float(np.clip(degerlik / tanindi, -1, 1)), [])


class HFMetinModeli:
    """Hugging Face'teki bir metin sınıflandırma modelini kullanır."""

    def __init__(self, model_adi: str, cihaz: str = "cpu"):
        from transformers import pipeline

        self.ad = model_adi
        self._p = pipeline("text-classification", model=model_adi, top_k=None,
                           device=0 if cihaz == "cuda" else -1)

    def tahmin(self, metin: str) -> MetinSonucu:
        if not metin or not metin.strip():
            return MetinSonucu(None, None, [])
        cikti = self._p(metin[:1000])
        if cikti and isinstance(cikti[0], list):
            cikti = cikti[0]
        return etiketleri_birlestir(cikti)


class SifirAtisMetinModeli:
    """Eğitimsiz (sıfır atış) sınıflandırma: model, "Bu metinde öfke var" gibi bir cümlenin
    metinden çıkıp çıkmadığına bakar. Çok dilli NLI modelleriyle çalışır."""

    ETIKETLER = {"öfke": "kizgin", "sevinç": "mutlu", "üzüntü": "uzgun", "sakinlik": "sakin"}
    SABLON = "Bu metinde {} duygusu var."

    def __init__(self, model_adi: str | None = None, cihaz: str = "cpu", pipeline_nesnesi=None):
        self.ad = model_adi or METIN_MODELI_KISAYOLLARI["sifir-atis"]
        if pipeline_nesnesi is not None:  # testler için
            self._p = pipeline_nesnesi
        else:
            from transformers import pipeline

            self._p = pipeline("zero-shot-classification", model=self.ad,
                               device=0 if cihaz == "cuda" else -1)

    def tahmin(self, metin: str) -> MetinSonucu:
        if not metin or len(kelimelere_ayir(metin)) < 2:
            return MetinSonucu(None, None, [])
        c = self._p(metin[:1000], candidate_labels=list(self.ETIKETLER), hypothesis_template=self.SABLON,
                    multi_label=False)
        olas = {self.ETIKETLER[e]: float(s) for e, s in zip(c["labels"], c["scores"])}
        degerlik = sum(DUYGU_CEMBERI[d][0] * p for d, p in olas.items())
        return MetinSonucu(olas, float(degerlik), [])


class KarmaMetinModeli:
    """Bir dil modelini (sıfır atış ya da Hugging Face) sözlükle birlikte kullanır.

    Dil modelleri bağlamı daha iyi anlar ama Türkçe olumsuzluk ve ironide sık yanılır; sözlük
    bunları kuralla yakalar. Sözlük olumsuzluk ya da ironi bulduğunda onun sözü daha ağır basar.
    Model bir cümlede hata verirse o cümle için sadece sözlük kullanılır.
    """

    def __init__(self, ana, sozluk: SozlukMetinModeli | None = None):
        self.ana = ana
        self.sozluk = sozluk or SozlukMetinModeli()
        self.ad = f"{getattr(ana, 'ad', 'model')}+sozluk"

    def tahmin(self, metin: str) -> MetinSonucu:
        s = self.sozluk.tahmin(metin)
        try:
            m = self.ana.tahmin(metin)
        except Exception:  # noqa: BLE001 - modelin tek bir cümlede çökmesi analizi durdurmasın
            return s
        if m.olasiliklar is None and m.degerlik is None:
            return s
        ozel = s.ironi or any("olumsuzluk" in i for i in s.ipuclari)
        w_s = 1.0 if ozel else 0.5
        if s.olasiliklar is None:
            w_s = 0.0
        olas = None
        if m.olasiliklar or s.olasiliklar:
            olas = {d: 0.0 for d in DUYGULAR4}
            toplam_w = 0.0
            for dag, w in ((m.olasiliklar, 1.0), (s.olasiliklar, w_s)):
                if dag and w:
                    for d in DUYGULAR4:
                        olas[d] += w * dag.get(d, 0.0)
                    toplam_w += w
            olas = {d: v / toplam_w for d, v in olas.items()}
        degerler = [(v, w) for v, w in ((m.degerlik, 1.0), (s.degerlik, max(w_s, 0.5))) if v is not None]
        degerlik = sum(v * w for v, w in degerler) / sum(w for _, w in degerler) if degerler else None
        etiket = _etiket_sec(olas, degerlik)
        model_etiketi = _etiket_sec(m.olasiliklar, m.degerlik)
        aciklama = (s.aciklama + " · " if s.ipuclari else "") + f"dil modeli: {GRUP_ADLARI.get(model_etiketi, INCE_ADLAR.get(model_etiketi, model_etiketi))}"
        bas = INCE_ADLAR.get(etiket) if etiket in DUYGULAR4 else GRUP_ADLARI.get(etiket, etiket)
        if not s.ipuclari:
            aciklama = f"{bas}: {aciklama}"
        return MetinSonucu(olas, degerlik, s.ipuclari, etiket, s.ince, aciklama, s.ironi)


def metin_modeli_yukle(ad: str | None, cihaz: str = "cpu", sozlukle: bool = True):
    """'sozluk', 'sifir-atis', bir Hugging Face model adı ya da 'yok'/None.

    Dil modeli indirilemez ya da yüklenemezse (internet yok, ad yanlış) uyarı verilir ve
    sözlükle devam edilir; dönen nesnenin `uyari` alanında Türkçe açıklama bulunur.
    """
    if not ad or ad == "yok":
        return None
    if ad == "sozluk":
        return SozlukMetinModeli()
    try:
        if ad == "sifir-atis":
            ana = SifirAtisMetinModeli(cihaz=cihaz)
        else:
            ana = HFMetinModeli(METIN_MODELI_KISAYOLLARI.get(ad, ad), cihaz=cihaz)
    except Exception as hata:  # noqa: BLE001
        model = SozlukMetinModeli()
        model.uyari = (f"Metin modeli \"{ad}\" yüklenemedi ({type(hata).__name__}); sözlükle devam edildi. "
                       "İnternet bağlantınızı ya da model adını kontrol edin.")
        warnings.warn(model.uyari, stacklevel=2)
        return model
    return KarmaMetinModeli(ana) if sozlukle else ana
