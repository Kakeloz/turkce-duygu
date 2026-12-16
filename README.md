# Türkçe Duygu 🎙️

**Türkçe konuşmadan hem ne söylendiğini hem de nasıl söylendiğini çıkaran açık kaynak araç.**

Whisper gibi araçlar konuşmayı yazıya döker ama sesteki duyguyu kaybeder: "Tamam." kelimesi
sevinçle de söylenebilir, öfkeyle de. Bu proje her cümle için şunları verir:

- **Metin:** Whisper ile Türkçe yazıya dökme
- **Duygu:** kızgın, sakin, mutlu, üzgün (ve güven oranı)
- **Ses özellikleri:** ses şiddeti, perde (sesin inceliği), konuşma hızı (hece/sn), duraklamalar
  ve bunların konuşmacının kendi ortalamasına göre kısa yorumu ("sesi yükselmiş, hızlı konuşuyor")

```
[00:03.59 - 00:06.28] Kızgın (%61)
    "Bunu sana kaç kere söyledim!"
    ses: -19.8 dB | perde: 149 Hz | hız: 3.7 hece/sn | duraklama: 0 → sesi yükselmiş, perdesi incelmiş, hızlı konuşuyor
[00:06.28 - 00:12.22] Üzgün (%58)
    "Artık hiçbir şeyin anlamı kalmadı."
    ses: -38.7 dB | perde: 93 Hz | hız: 2.2 hece/sn | duraklama: 1 → sesi alçalmış, perdesi kalınlaşmış, tonlaması düz
```
*(Örnek çıktı yapay test sesinden alınmıştır, gerçek bir kayıt değildir.)*

## Nasıl çalışıyor?

```
ses dosyası ──► Whisper ──► zaman damgalı cümleler
                               │
                               ├──► her cümlenin sesi ──► duygu modeli ──► duygu + güven
                               └──► her cümlenin sesi ──► ses özellikleri ──► şiddet, perde, hız, duraklama
```

**Neden sadece ses yüksekliği yetmez?** Kızgınlık da sevinç de yüksek sesli olabilir. İkisini ayıran çoğu
zaman perdenin ne kadar oynadığı, konuşma hızı ve duraklamalardır. Üzüntüde ses alçalır, perde düşer ve
düzleşir, duraklamalar artar. Bu yüzden araç bu ölçümlerin hepsini birlikte kullanır.

**Dürüst not:** Burada sıfırdan dev bir model eğitilmiyor. Milyonlarca saat konuşma dinlemiş hazır bir
model (wav2vec2 / HuBERT / Whisper kodlayıcısı) alınıyor ve Türkçe duygulu kayıtlarla **ince ayar**
yapılıyor. Az veriyle iyi sonuç almanın en gerçekçi yolu bu.

## Kurulum

Python 3.9 veya üstü gerekir.

```bash
git clone https://github.com/KULLANICI_ADINIZ/turkce-duygu.git
cd turkce-duygu
pip install -e .
```

İlk çalıştırmada Whisper ve temel model Hugging Face'ten otomatik indirilir (birkaç yüz MB).
mp3/m4a dosyaları için bilgisayarda `ffmpeg` kurulu olmalı.

## Kullanım

**1. Sadece ses özellikleri** (model gerekmez):
```bash
turkce-duygu ozellik kayit.wav
```

**2. Tam analiz** (metin + duygu + ses özellikleri):
```bash
turkce-duygu analiz kayit.mp3 --model modeller/benim_modelim
turkce-duygu analiz kayit.mp3 --model modeller/benim_modelim --json sonuc.json   # JSON olarak da kaydet
turkce-duygu analiz kayit.mp3 --model ... --whisper medium                         # daha doğru yazıya dökme
turkce-duygu analiz kayit.wav --model ... --metinsiz                               # Whisper olmadan, 4 sn'lik parçalarla
```

**3. Python içinden:**
```python
from turkce_duygu.analiz import analiz_et
sonuc = analiz_et("kayit.wav", "modeller/benim_modelim")
for parca in sonuc["parcalar"]:
    print(parca["metin"], parca.get("duygu_adi"), parca["ses_yorumu"])
```

## Kendi modelini eğitmek

### Veri biçimi

Bir CSV dosyası hazırlayın (Excel'de de yapılabilir, UTF-8 kaydedin):

```csv
dosya,duygu,konusmaci
sesler/ali_kizgin_01.wav,kizgin,ali
sesler/ayse_mutlu_07.wav,mutlu,ayse
```

- `dosya`: ses dosyasının yolu (CSV'nin bulunduğu klasöre göre)
- `duygu`: `kizgin`, `sakin`, `mutlu`, `uzgun` (İngilizce `angry`, `happy` gibi adlar otomatik çevrilir; yeni duygular da eklenebilir)
- `konusmaci`: kim konuşuyor. **Çok önemli:** verilirse test, modelin eğitimde hiç duymadığı kişilerle yapılır.
  Verilmezse model aynı kişinin sesini ezberleyip yüksek ama yanıltıcı bir doğruluk gösterebilir.

Sesler duygu adlı klasörlerdeyse CSV'yi otomatik oluşturabilirsiniz:
```bash
python scripts/klasorden_csv.py "veri_klasoru" veri/etiketler.csv --konusmaci-regex "^([a-z]+)_"
```

### Eğitim

```bash
# Önerilen: hazır büyük modele ince ayar (GPU ile dakikalar, CPU'da saatler sürebilir)
turkce-duygu egit veri/etiketler.csv --cikti modeller/benim_modelim

# Hızlı taban çizgisi: sadece ses özelliklerinden (GPU gerekmez, ~1 dakika)
turkce-duygu egit veri/etiketler.csv --yontem prozodi --cikti modeller/prozodi
turkce-duygu analiz kayit.wav --model modeller/prozodi/prozodi_modeli.joblib
```

Faydalı ayarlar: `--temel-model` (varsayılan `facebook/wav2vec2-xls-r-300m`), `--devir 10`, `--grup 8`,
`--kodlayiciyi-dondur` (sadece en üst katman öğrenir; CPU'da hızlı, daha az doğru).
GPU'nuz yoksa ücretsiz Google Colab GPU'su ile eğitebilirsiniz.

Veri üç parçaya bölünür: **eğitim**, en iyi deviri seçmek için **doğrulama** ve en sonda bir kez
ölçülen **test**. Sonuçlar `sonuclar.json` dosyasına yazılır (doğruluk, makro F1, karışıklık matrisi).

### Kodun çalıştığını denemek (internet ve gerçek veri olmadan)

```bash
python scripts/sentetik_veri_uret.py deneme_veri          # 288 YAPAY ses üretir
python scripts/kucuk_deneme_modeli.py deneme_temel        # küçük, rastgele bir model kurar
turkce-duygu egit deneme_veri/etiketler.csv --yontem prozodi --cikti deneme/prozodi
turkce-duygu egit deneme_veri/etiketler.csv --temel-model deneme_temel --cikti deneme/ince --devir 3
pytest -q
```
Yapay seslerde prozodi modeli eğitimde duyulmamış "konuşmacıda" %91,7 doğruluk verdi. Bu sadece
**kodun doğru çalıştığını** gösterir; yapay sesler gerçek insan konuşması değildir ve gerçek Türkçe
konuşmadaki başarı hakkında hiçbir şey söylemez.

## Türkçe veri setleri

Ayrıntılar ve lisanslar: [docs/ARASTIRMA.md](docs/ARASTIRMA.md)

- **TurEV-DB:** 6 kişi, 1.735 kayıt, 4 duygu. Açıkça indirilebilir ama lisansı ticari olmayan ve
  değiştirilmemiş kullanıma izin veriyor (CC BY-NC-ND 4.0). Kendi bilgisayarınızda deneme için uygun;
  **ses dosyalarını bu depoya koymayın.**
- **Oflazoğlu ve Yıldırım (2011):** 5.304 film kesiti, 6 duygu; yazarlardan izinle.

## Yol haritası

- [x] Whisper + duygu + ses özellikleri birleşik analiz (Türkçe)
- [x] İnce ayar ve hafif prozodi modeli eğitimi
- [ ] Gerçek Türkçe veriyle eğitilmiş ilk modelin paylaşılması
- [ ] **Açık lisanslı Türkçe duygu veri seti:** gönüllülerin kendi sesini kaydedip bağışlayabileceği basit bir site
- [ ] Nötr, korku, şaşkınlık gibi yeni duygular
- [ ] Ses + metni birlikte değerlendiren model ("Harika!" sözü ile alaycı ton çelişkisi)
- [ ] İngilizce desteği (topluluk yardımıyla)
- [ ] Basit web arayüzü (dosya yükle, sonucu gör)

## Katkıda bulunmak

Her türlü katkıya açığız: Türkçe duygulu kayıt bağışı, etiketleme, kod, çeviri, hata bildirimi.
Bir "Issue" açmanız yeterli.

## Lisans

Kod **MIT Lisansı** ile açıktır: herkes kullanabilir, değiştirebilir, ticari işlerde de kullanabilir;
tek şart lisans ve telif notunun korunmasıdır. Ayrıntı: [LICENSE](LICENSE)

Not: Bu lisans sadece **kod** için geçerlidir. Veri setleri ve onlarla eğitilmiş modeller kendi lisanslarına tabidir
(örneğin TurEV-DB ticari olmayan kullanıma izin verir).
