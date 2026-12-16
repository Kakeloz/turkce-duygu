"""Tarayıcıda açılan arayüz: kod bilmeyen kişilerin de aracı kullanabilmesi için.

Üç sekme:
1. Ses / video: dosya yükle ya da mikrofona konuş; cümle cümle duygu, konuşmacılara göre
   renkli zaman çizelgesi ve CSV/JSON indirme.
2. Yazı: bir ya da birkaç cümle yaz; her cümlenin duygusu ve nedeni.
3. Bilgi: sonuçların nasıl okunacağı.

Çalıştırma: turkce-duygu arayuz   → tarayıcıda http://127.0.0.1:7860 açılır.
`--paylas` ile geçici bir herkese açık bağlantı oluşturulur; o bağlantıyı bilen herkes
sizin bilgisayarınızda çalışan aracı kullanabilir, dikkatli paylaşın.
"""

from __future__ import annotations

import html
import json
import tempfile
from pathlib import Path

from .sabitler import DUYGU_ADLARI, VARSAYILAN_WHISPER

RENKLER = {"kizgin": "#d9534f", "mutlu": "#f0ad4e", "uzgun": "#5b7fde", "sakin": "#5cb85c"}
BELIRSIZ_RENK = "#b0b0b0"

BILGI = """
**Nasıl okunur?**

- Her cümle için iki şeye bakılır: **ses tonu** (ne kadar yüksek sesle, hızlı ve değişken konuşulduğu,
  konuşmacının kendi olağan sesine göre) ve **kelimeler** (olumlu mu olumsuz mu, hangi duyguya işaret ediyor).
- Ses tonu enerjiyi söyler (kızgın ve mutlu enerjiktir, üzgün ve sakin durgundur). Kelimeler yönü söyler
  (olumlu ya da olumsuz). İkisi birleşince dört duygudan biri seçilir.
- **Emin değilim** yazıyorsa ipuçları zayıf ya da birbirini tutmuyor demektir; o cümleye güvenmeyin.
- **Ses ve kelimeler çelişiyor** yazıyorsa ironi, şaka ya da bastırılmış duygu olabilir.
- Sonuçlar tahmindir, kesin yargı değildir. Kişiler hakkında karar vermek için tek başına kullanmayın.
"""


def _sure(sn: float) -> str:
    return f"{int(sn // 60):02d}:{sn % 60:04.1f}"


def _tablo_satirlari(sonuc: dict) -> list[list]:
    satirlar = []
    for k in sonuc["parcalar"]:
        duygu = (f"{k['duygu_adi']} (%{k['guven'] * 100:.0f})" if "duygu" in k
                 else k.get("enerji_tahmini", "-"))
        if k.get("belirsiz"):
            duygu += " · emin değilim"
        elif k.get("kaynaklar_uyumlu") is False:
            duygu += " · ses ve kelimeler çelişiyor"
        if k.get("ironi_suphesi"):
            duygu += " · ironi olabilir"
        satirlar.append([
            f"{_sure(k['baslangic'])}-{_sure(k['bitis'])}", k.get("konusmaci") or "", k["metin"], duygu,
            k["ses_yorumu"], k["kelime_yorumu"] if k["metin"] else "",
        ])
    return satirlar


def zaman_cizelgesi_html(sonuc: dict) -> str:
    """Konuşmacı başına bir satır; her cümle duygusunun renginde bir kutu."""
    parcalar = sonuc.get("parcalar") or []
    if not parcalar:
        return ""
    toplam = max(sonuc.get("sure_sn") or 0, max(p["bitis"] for p in parcalar)) or 1.0
    kisiler: list[str] = []
    for p in parcalar:
        k = p.get("konusmaci") or "Konuşmacı"
        if k not in kisiler:
            kisiler.append(k)
    satirlar = []
    for kisi in kisiler:
        kutular = []
        for p in parcalar:
            if (p.get("konusmaci") or "Konuşmacı") != kisi:
                continue
            sol = 100 * p["baslangic"] / toplam
            gen = max(0.4, 100 * (p["bitis"] - p["baslangic"]) / toplam)
            renk = RENKLER.get(p.get("duygu"), BELIRSIZ_RENK)
            saydam = 0.45 if p.get("belirsiz") or "duygu" not in p else 1.0
            ad = p.get("duygu_adi") or p.get("enerji_tahmini") or "karar yok"
            ipucu = html.escape(f"{_sure(p['baslangic'])} {ad}: {p.get('metin') or ''}"[:300], quote=True)
            kutular.append(f'<div title="{ipucu}" style="position:absolute;left:{sol:.2f}%;width:{gen:.2f}%;'
                           f'top:2px;bottom:2px;background:{renk};opacity:{saydam};border-radius:3px"></div>')
        satirlar.append(
            '<div style="display:flex;align-items:center;margin:4px 0">'
            f'<div style="width:110px;font-size:13px;overflow:hidden;text-overflow:ellipsis">{html.escape(kisi)}</div>'
            '<div style="position:relative;flex:1;height:22px;background:rgba(127,127,127,.12);border-radius:4px">'
            + "".join(kutular) + "</div></div>")
    lejant = " ".join(f'<span style="display:inline-block;width:12px;height:12px;background:{r};'
                      f'border-radius:2px;margin:0 4px 0 10px"></span>{DUYGU_ADLARI[d]}' for d, r in RENKLER.items())
    lejant += (f'<span style="display:inline-block;width:12px;height:12px;background:{BELIRSIZ_RENK};'
               'border-radius:2px;margin:0 4px 0 10px"></span>karar yok · soluk kutu: emin değilim')
    return (f'<div style="font-size:13px;margin-bottom:6px">{lejant}</div>' + "".join(satirlar)
            + f'<div style="font-size:12px;text-align:right;opacity:.7">toplam {_sure(toplam)}</div>')


def ozet_metni(sonuc: dict) -> str:
    oz = sonuc["ozet"]
    paylar = ", ".join(f"{DUYGU_ADLARI.get(d, d)} %{v * 100:.0f}" for d, v in oz["duygu_paylari"].items())
    satir = [f"**Genel:** {paylar}" if paylar else "**Genel:** duygu kararı verilemedi"]
    if len(oz.get("konusmaci_baskin_duygu", {})) > 1:
        satir.append("**Konuşmacılar:** " + ", ".join(
            f"{k}: {DUYGU_ADLARI.get(d, d)}" for k, d in oz["konusmaci_baskin_duygu"].items()))
    if oz.get("belirsiz_parca"):
        satir.append(f"{oz['belirsiz_parca']} cümlede emin değilim.")
    satir += [f"_{n}_" for n in sonuc.get("notlar", [])]
    return "\n\n".join(satir)


def metin_analizi(metin: str, model) -> tuple[list[list], str]:
    from .metin_olcum import etiket_adi

    cumleler = [c.strip() for c in (metin or "").splitlines() if c.strip()]
    if not cumleler:
        return [], "Bir ya da birkaç cümle yazın (her satıra bir cümle)."
    satirlar = []
    for c in cumleler:
        s = model.tahmin(c)
        sonuc = etiket_adi(s.etiket) + (" · ironi olabilir" if s.ironi else "")
        satirlar.append([c, sonuc, s.aciklama])
    return satirlar, ""


def arayuz_olustur(ses_modeli: str | None = None, whisper_modeli: str = VARSAYILAN_WHISPER,
                   metin_modeli: str = "sozluk", cihaz: str = "cpu", analiz_fonksiyonu=None):
    import gradio as gr

    from .analiz import analiz_et, csv_yaz, modelleri_yukle, parca_satirlari

    analiz = analiz_fonksiyonu or analiz_et
    modeller, yukleme_notlari = ({}, []) if analiz_fonksiyonu else modelleri_yukle(ses_modeli, metin_modeli, cihaz)
    yazi_modeli = modeller.get("metin")
    if yazi_modeli is None:
        from .metin_duygu import SozlukMetinModeli

        yazi_modeli = SozlukMetinModeli()
    klasor = Path(tempfile.mkdtemp(prefix="turkce_duygu_"))

    def calistir(ses_yolu, vokal, konusmaci, metinsiz, hf_token):
        if not ses_yolu:
            return [], "Önce bir ses ya da video dosyası yükleyin veya mikrofonla kaydedin.", "", None, None
        try:
            ek = {"modeller": modeller} if not analiz_fonksiyonu else {}
            sonuc = analiz(ses_yolu, ses_modeli=ses_modeli, whisper_modeli=whisper_modeli,
                           metin_modeli=metin_modeli, cihaz=cihaz, vokal_ayir=vokal, metinsiz=metinsiz,
                           konusmaci_ayir=konusmaci, hf_token=(hf_token or None), **ek)
        except Exception as hata:  # noqa: BLE001 - arayüzde çökmek yerine sebebi göster
            return [], f"**Analiz yapılamadı:** {hata}", "", None, None
        sonuc["notlar"] = yukleme_notlari + sonuc["notlar"]
        ad = Path(ses_yolu).stem
        csv_yolu, json_yolu = klasor / f"{ad}.csv", klasor / f"{ad}.json"
        csv_yaz(parca_satirlari(sonuc), csv_yolu)
        json_yolu.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
        return (_tablo_satirlari(sonuc), ozet_metni(sonuc), zaman_cizelgesi_html(sonuc),
                str(csv_yolu), str(json_yolu))

    def yazi_calistir(metin):
        return metin_analizi(metin, yazi_modeli)

    with gr.Blocks(title="Türkçe Duygu", analytics_enabled=False) as uygulama:
        gr.Markdown("# Türkçe Duygu\nKonuşmayı yazıya döker; her cümlede ses tonuna ve kelimelere "
                    "bakarak duyguyu tahmin eder. Sonuçlar tahmindir, kesin yargı değildir.")
        with gr.Tab("Ses / video"):
            with gr.Row():
                ses = gr.Audio(sources=["upload", "microphone"], type="filepath",
                               label="Ses (video için yandaki dosya kutusunu kullanın)")
                with gr.Column():
                    video = gr.File(label="Video ya da başka ses dosyası (mp4, mkv, m4a...)", type="filepath")
                    vokal = gr.Checkbox(label="Arka plan müziğini ayır (dizi/film için; Demucs kurulu olmalı, yavaş)")
                    konusmaci = gr.Checkbox(label="Konuşmacıları ayır (Hugging Face anahtarı gerekir)")
                    hf_token = gr.Textbox(label="Hugging Face anahtarı (sadece konuşmacı ayırma için)",
                                          type="password")
                    metinsiz = gr.Checkbox(label="Yazıya dökme (sadece ses tonu)")
                    dugme = gr.Button("Analiz et", variant="primary")
            ozet = gr.Markdown()
            cizelge = gr.HTML()
            tablo = gr.Dataframe(headers=["Zaman", "Konuşmacı", "Söylenen", "Duygu", "Ses tonu", "Kelimeler"],
                                 wrap=True)
            with gr.Row():
                csv_dosya = gr.File(label="CSV indir (Excel)")
                json_dosya = gr.File(label="JSON indir (tüm ayrıntılar)")

            def sec(ses_yolu, video_yolu, *digerleri):
                return calistir(video_yolu or ses_yolu, *digerleri)

            dugme.click(sec, [ses, video, vokal, konusmaci, metinsiz, hf_token],
                        [tablo, ozet, cizelge, csv_dosya, json_dosya])
        with gr.Tab("Yazı"):
            gr.Markdown("Her satıra bir cümle yazın. Araç her cümlenin duygusunu ve **neden** öyle "
                        "düşündüğünü gösterir.")
            yazi = gr.Textbox(lines=6, label="Cümleler",
                              placeholder="Hiç mutlu değilim.\nHarika ya, yine otobüsü kaçırdım.\n"
                                          "Sınavı geçtim, havalara uçuyorum!")
            yazi_dugme = gr.Button("Duyguyu bul", variant="primary")
            yazi_uyari = gr.Markdown()
            yazi_tablo = gr.Dataframe(headers=["Cümle", "Duygu", "Neden"], wrap=True)
            yazi_dugme.click(yazi_calistir, [yazi], [yazi_tablo, yazi_uyari])
        with gr.Tab("Nasıl okunur?"):
            gr.Markdown(BILGI)
    return uygulama
