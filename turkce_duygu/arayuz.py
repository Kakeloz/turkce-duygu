"""Tarayıcıda açılan basit arayüz: ses dosyasını yükle ya da mikrofona konuş, sonucu gör.

Kod bilmeyen kişilerin de aracı kullanabilmesi için. Gradio (Apache-2.0) kullanır.
Kurulum: pip install "turkce-duygu[arayuz]"
Çalıştırma: turkce-duygu arayuz   → tarayıcıda http://127.0.0.1:7860 açılır.
`--paylas` ile geçici bir herkese açık bağlantı oluşturulur; o bağlantıyı bilen herkes
sizin bilgisayarınızda çalışan aracı kullanabilir, dikkatli paylaşın.
"""

from __future__ import annotations

from .sabitler import DUYGU_ADLARI, VARSAYILAN_WHISPER


def _tablo_satirlari(sonuc: dict) -> list[list]:
    satirlar = []
    for k in sonuc["parcalar"]:
        duygu = (f"{k['duygu_adi']} (%{k['guven'] * 100:.0f})" if "duygu" in k
                 else k.get("enerji_tahmini", "-"))
        if k.get("belirsiz"):
            duygu += " · emin değil"
        elif k.get("kaynaklar_uyumlu") is False:
            duygu += " · ses ve kelimeler çelişiyor"
        satirlar.append([
            f"{k['baslangic']:.1f}-{k['bitis']:.1f}", k.get("konusmaci") or "", k["metin"], duygu,
            k["ses_yorumu"], k["kelime_yorumu"] if k["metin"] else "",
        ])
    return satirlar


def arayuz_olustur(ses_modeli: str | None = None, whisper_modeli: str = VARSAYILAN_WHISPER,
                   metin_modeli: str = "sozluk", cihaz: str = "cpu", analiz_fonksiyonu=None):
    import gradio as gr

    from .analiz import analiz_et

    analiz = analiz_fonksiyonu or analiz_et

    def calistir(ses_yolu, vokal, metinsiz):
        if not ses_yolu:
            return [], "Önce bir ses dosyası yükleyin ya da kaydedin.", None
        sonuc = analiz(ses_yolu, ses_modeli=ses_modeli, whisper_modeli=whisper_modeli,
                       metin_modeli=metin_modeli, cihaz=cihaz, vokal_ayir=vokal, metinsiz=metinsiz)
        oz = sonuc["ozet"]
        ozet = ", ".join(f"{DUYGU_ADLARI.get(d, d)} %{v * 100:.0f}" for d, v in oz["duygu_paylari"].items())
        metin = (f"**Genel:** {ozet}" if ozet else "**Genel:** duygu kararı verilemedi") + \
                "".join(f"\n\n_{n}_" for n in sonuc["notlar"])
        return _tablo_satirlari(sonuc), metin, sonuc

    with gr.Blocks(title="Türkçe Duygu", analytics_enabled=False) as uygulama:
        gr.Markdown("# Türkçe Duygu\nKonuşmayı yazıya döker; her cümlede ses tonuna ve kelimelere "
                    "bakarak duyguyu tahmin eder. Sonuçlar tahmindir, kesin yargı değildir.")
        with gr.Row():
            ses = gr.Audio(sources=["upload", "microphone"], type="filepath", label="Ses")
            with gr.Column():
                vokal = gr.Checkbox(label="Arka plan müziğini ayır (Demucs kurulu olmalı, yavaş)")
                metinsiz = gr.Checkbox(label="Yazıya dökme (sadece ses tonu)")
                dugme = gr.Button("Analiz et", variant="primary")
        ozet = gr.Markdown()
        tablo = gr.Dataframe(headers=["Zaman (sn)", "Konuşmacı", "Söylenen", "Duygu", "Ses tonu", "Kelimeler"],
                             wrap=True)
        ayrinti = gr.JSON(label="Tüm ayrıntılar")
        dugme.click(calistir, [ses, vokal, metinsiz], [tablo, ozet, ayrinti])
    return uygulama
