"""Whisper'ın yazıya döktüğü kelimelerden duygu tahmini.

Neden gerekli: araştırmalar, sesin tonunun en çok "enerjiyi" (uyarılmışlık: heyecanlı mı,
durgun mu) iyi gösterdiğini, duygunun olumlu mu olumsuz mu olduğunu (değerlik) ise
kelimelerin daha iyi gösterdiğini buluyor. Örneğin kızgın ve sevinçli bir ses ikisi de
yüksek ve hızlı olabilir; ayrımı çoğu zaman söylenen sözler yapar.
Bu yüzden araç ses tonunu ve kelimeleri ayrı ayrı okuyup sonra birleştirir.

Üç metin modeli var:
- "sozluk": bu projeye ait küçük Türkçe duygu sözlüğü. İnternet ve indirme gerektirmez,
  her zaman çalışır ama kaba bir yöntemdir (ironiyi, bağlamı anlamaz).
- "sifir-atis": çok dilli mDeBERTa modeli (MIT lisansı), eğitim yapmadan Türkçe metne
  "öfke / sevinç / üzüntü / sakinlik" etiketlerinden en uygununu seçer. İlk kullanımda
  Hugging Face'ten yaklaşık 1 GB indirir.
- Herhangi bir Hugging Face metin sınıflandırma modeli (ör. Türkçe duygu ya da olumlu/olumsuz
  modeli). Etiketleri otomatik olarak bu aracın etiketlerine eşlenir. Lisansını kendiniz kontrol edin.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from .sabitler import DORT_DUYGUYA, DUYGU_CEMBERI, ETIKET_ESLEME, METIN_MODELI_KISAYOLLARI

DUYGULAR4 = ["kizgin", "sakin", "mutlu", "uzgun"]


@dataclass
class MetinSonucu:
    """Bir metin parçasından çıkan duygu bilgisi.

    olasiliklar: 4 duygu üzerinde olasılık, metinde duygu ipucu yoksa None.
    degerlik: -1 (çok olumsuz) ile +1 (çok olumlu) arası, ipucu yoksa None.
    ipuclari: kararı etkileyen kelimeler (açıklama için).
    """

    olasiliklar: dict[str, float] | None
    degerlik: float | None
    ipuclari: list[str] = field(default_factory=list)


def turkce_kucuk(metin: str) -> str:
    """Türkçeye uygun küçük harf: I → ı, İ → i."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def kelimelere_ayir(metin: str) -> list[str]:
    metin = turkce_kucuk(metin).replace("’", "'")
    # Kesme işaretinden sonraki eki at: "Ali'ye" → "ali"
    return [k.split("'")[0] for k in re.findall(r"[a-zçğıöşüâîû']+", metin) if k.split("'")[0]]


# ---------------------------------------------------------------------------
# 1) Sözlük yöntemi
# ---------------------------------------------------------------------------
# Biçim: "kök*" = bu kökle başlayan her kelime, "kelime" = sadece bu kelime,
# "çok_güzel" = iki kelimelik ifade.
# Değer: (duygu, ağırlık). "olumlu"/"olumsuz" sadece değerlik taşır, belirli bir duygu değil.
# Türkçe eklemeli bir dil olduğu için çoğu giriş köktür. Başka anlamlı kelimelerle
# karışabilecek kısa kökler (ör. "kız", "gül", "sev") bilerek tam kelime olarak yazıldı.
_SOZLUK_HAM = {
    "kizgin": {
        2.0: "sinirlen* sinirli* sinirden sinirim sinirimi öfke* öfkelen* kızgın* kızdım kızıyorum kızdırma* "
             "kızdırıyor* nefret* defol* kahrol* lanet* kudur* çıldırt* delirt* hiddet* gerizekalı* "
             "şerefsiz* haysiyetsiz* terbiyesiz* küstah* utanmaz*",
        1.5: "bıktım bıktın bıktık bıkkın* usandım rezil* rezalet* aptal* salak* iğrenç* tiksin* "
             "yeter hesabını sus susun bağırma* bağırıyor* bağırdı* haksızlık* ayıp kabul_edilemez",
        1.0: "saçma* saçmalık* kahretsin beter* katlanamıyorum dayanamıyorum",
    },
    "mutlu": {
        2.0: "mutlu* mutluyum sevin* sevinç* harika* mükemmel* şahane* muhteşem* bayıldım yaşasın "
             "oley kahkaha* eğlen* neşe* neşeli* heyecanlı* heyecanlıyım",
        1.5: "süper* müthiş* keyif* keyifli* güldüm gülüyorum gülüyor güldük bravo aferin tebrik* "
             "kazandık kazandım başardık başardım başardın seviyorum sevdim severim aşkım müjde* "
             "çok_güzel çok_iyi",
        1.0: "güzel* hoş* tatlı* teşekkür* sağol* sağ_ol helal iyi_ki",
    },
    "uzgun": {
        2.0: "üzgün* üzüldüm üzülüyorum üzücü* üzüntü* ağladım ağlıyorum ağlıyor ağlama* gözyaşı* "
             "keder* hüzün* hüzünlü* mutsuz* çaresiz* umutsuz* perişan* vefat* öldü ölüm* yas",
        1.5: "kırıldım kırgın* yalnız* yalnızım kaybettim kaybettik pişman* maalesef yazık keşke "
             "özledim özlüyorum özledik dertli* zavallı* mahvoldum mahvoldu elveda yıkıldım",
        1.0: "yorgun* bitkin* acı acıyor* dert* üzül* hayal_kırıklığı hayal_kırıklığına hayal_kırıklığıyım",
    },
    "sakin": {
        1.5: "sakin* huzur* huzurlu* rahatladım rahatlad* dingin* sakinleş* merak_etme endişelenme "
             "sorun_yok",
        0.7: "rahat rahatım tamam peki olur anladım normal idare_eder",
    },
    "korku": {
        2.0: "korktum korkuyorum korkuyor korkunç* kork* endişe* endişeli* kaygı* panik* tedirgin* dehşet*",
    },
    "olumsuz": {
        1.0: "kötü* berbat* felaket* sorun* problem* rahatsız* zor* yanlış* sevmiyorum sevmedim istemiyorum",
    },
    "olumlu": {
        1.0: "iyi* doğru",
    },
}

# Kelimeden sonra gelince anlamı ters çeviren sözcükler.
_OLUMSUZLUK = {"değil", "değilim", "değilsin", "değiliz", "değildi", "değildim", "yok", "olmadı", "olmaz"}
# Ağırlığı artıran sözcükler (bir sonraki kelimeyi etkiler).
_PEKISTIRME = {"çok", "aşırı", "fazla", "son", "gerçekten", "cidden", "resmen", "inanılmaz", "acayip"}

# Fiillerde olumsuzluk eki: kökten hemen sonra -me/-ma ("sevmiyorum", "üzülmedim", "kızmaz").
_FIIL_OLUMSUZ = re.compile(r"^m[ıiuü]yor|^m[ae]d[ıiuü]|^m[ae]z|^m[ae]m[ıi]ş|^m[ae]y[ae]c|^m[ae]m$|^m[ae]$|^m[ae]s[ıi]n")


def _sozluk_derle():
    tam, kok = {}, []
    for duygu, kademeler in _SOZLUK_HAM.items():
        for agirlik, girisler in kademeler.items():
            for g in girisler.split():
                g = turkce_kucuk(g).replace("_", " ")  # "çok_güzel" → iki kelimelik giriş
                if g.endswith("*"):
                    kok.append((g[:-1], duygu, agirlik))
                else:
                    tam[g] = (duygu, agirlik)
    kok.sort(key=lambda x: -len(x[0]))  # en uzun kök önce eşleşsin ("rahatsız" > "rahat")
    return tam, kok


_TAM, _KOK = _sozluk_derle()


def _esle(kelime: str):
    """Kelimeyi sözlükte arar. (duygu, ağırlık, eklerde olumsuzluk var mı) döner."""
    if kelime in _TAM:
        duygu, agirlik = _TAM[kelime]
        return duygu, agirlik, False
    for kok, duygu, agirlik in _KOK:
        if kelime.startswith(kok):
            kalan = kelime[len(kok):]
            return duygu, agirlik, bool(_FIIL_OLUMSUZ.match(kalan))
    return None


def _degerlik(duygu: str) -> float:
    if duygu == "olumlu":
        return 1.0
    if duygu == "olumsuz":
        return -1.0
    return DUYGU_CEMBERI[duygu][0]


class SozlukMetinModeli:
    """İnternetsiz, kurala dayalı Türkçe duygu sözlüğü."""

    ad = "sozluk"

    def tahmin(self, metin: str) -> MetinSonucu:
        kelimeler = kelimelere_ayir(metin or "")
        puan = {d: 0.0 for d in DUYGULAR4}
        degerlik_toplam, agirlik_toplam = 0.0, 0.0
        ipuclari = []
        i = 0
        while i < len(kelimeler):
            k = kelimeler[i]
            # İki kelimelik girişleri önce dene
            ikili = f"{k} {kelimeler[i + 1]}" if i + 1 < len(kelimeler) else None
            eslesme, atla = None, 1
            if ikili and ikili in _TAM:
                eslesme, atla = (*_TAM[ikili], False), 2
            else:
                eslesme = _esle(k)
            if eslesme:
                duygu, agirlik, ek_olumsuz = eslesme
                if i > 0 and kelimeler[i - 1] in _PEKISTIRME:
                    agirlik *= 1.5
                sonraki = kelimeler[i + atla] if i + atla < len(kelimeler) else ""
                olumsuz = ek_olumsuz or sonraki in _OLUMSUZLUK or (i > 0 and kelimeler[i - 1] == "hiç"
                                                                   and duygu in ("mutlu", "olumlu", "sakin"))
                deg = _degerlik(duygu)
                ifade = " ".join(kelimeler[i:i + atla])
                if olumsuz:
                    # "mutlu değilim" → olumsuz ama ne kadar? Yarım ağırlıkla tersine çevir.
                    deg, agirlik = -deg * 0.6, agirlik * 0.6
                    hedef = "uzgun" if deg < 0 else "sakin"
                    ipuclari.append(f"{ifade} (olumsuz)")
                else:
                    hedef = DORT_DUYGUYA.get(duygu)
                    ipuclari.append(ifade)
                if hedef:
                    puan[hedef] += agirlik
                degerlik_toplam += deg * agirlik
                agirlik_toplam += agirlik
            i += atla

        if agirlik_toplam == 0:
            return MetinSonucu(None, None, [])
        degerlik = float(np.tanh(degerlik_toplam / max(agirlik_toplam, 1.0)))
        if sum(puan.values()) == 0:
            # Sadece genel olumlu/olumsuz kelimeler var: duygu belirsiz, değerlik var.
            return MetinSonucu(None, degerlik, ipuclari)
        # Puanları olasılığa çevir; küçük bir taban değerle hiçbir duyguyu sıfırlama.
        taban = 0.3
        toplam = sum(puan.values()) + taban * len(puan)
        olas = {d: (puan[d] + taban) / toplam for d in DUYGULAR4}
        return MetinSonucu(olas, degerlik, ipuclari)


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


def metin_modeli_yukle(ad: str | None, cihaz: str = "cpu"):
    """'sozluk', 'sifir-atis', bir Hugging Face model adı ya da 'yok'/None."""
    if not ad or ad == "yok":
        return None
    if ad == "sozluk":
        return SozlukMetinModeli()
    if ad == "sifir-atis":
        return SifirAtisMetinModeli(cihaz=cihaz)
    return HFMetinModeli(METIN_MODELI_KISAYOLLARI.get(ad, ad), cihaz=cihaz)
