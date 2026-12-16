# Türkçe Duygu 🎙️

**Türkçe konuşmadan hem ne söylendiğini hem de nasıl söylendiğini çıkaran açık kaynak araç.**

Whisper gibi araçlar konuşmayı yazıya döker ama sesteki duyguyu kaybeder. Bu araç her cümle için
**ses tonunu** (ne kadar yüksek, ne kadar hızlı, perde ne kadar oynuyor) ve **kelimeleri** (ne söylendiği)
birlikte değerlendirir ve şunları verir:

- **Metin:** Whisper ile Türkçe yazıya dökme (kelime zamanları, sessizlik ve uydurma metin filtresiyle)
- **Duygu:** kızgın, sakin, mutlu, üzgün, güven oranı ve **neden** o kararın verildiği
- **Ses ölçümleri:** ses şiddeti, perde, konuşma hızı (hece/sn), duraklamalar
- **Uyarılar:** araç emin değilse "(emin değil)", ses ile kelimeler çelişiyorsa bunu açıkça yazar

**Hiç model eğitmeden çalışır.** Varsayılan modda ses tonu ölçümleri ve Türkçe bir duygu sözlüğü birlikte kullanılır.
İsterseniz hazır bir ses duygu modeli ya da kendi eğittiğiniz model de eklenebilir.

```
[00:04.11 - 00:06.28] Kızgın (%85)
    "Bıktım artık, yeter! Bu ne rezalet."
    ses: çok enerjik (tonlaması hareketli, hızlı konuşuyor, sesi yükselmiş) · kelimeler: olumsuz ("bıktım", "yeter", "rezalet")
    ölçüm: -26.3 dB | perde 245 Hz | hız 5.1 hece/sn | duraklama 0
[00:06.28 - 00:15.45] Üzgün (%87)
    "Çok üzgünüm, annemi özledim."
    ses: çok durgun (sesi alçalmış, yavaş konuşuyor, tonlaması düz) · kelimeler: olumsuz ("üzgünüm", "özledim")
    ölçüm: -43.1 dB | perde 184 Hz | hız 1.7 hece/sn | duraklama 6

Özet (konuşma süresine göre): Üzgün %42, Sakin %30, Kızgın %18, Mutlu %10
```
*(Örnek çıktı yapay test sesinden alınmıştır, gerçek bir kayıt değildir. Gerçek konuşmada başarı henüz ölçülmedi.)*

## Nasıl çalışıyor?

Araştırmalar şunu gösteriyor: **ses tonu**, kişinin ne kadar *enerjik* (heyecanlı, gergin) olduğunu iyi anlatır,
**kelimeler** ise duygunun *olumlu mu olumsuz mu* olduğunu daha iyi anlatır (Atmaja ve Akagi, 2022).
Bu araç ikisini bir "duygu çemberi" üzerinde birleştirir:

```
                    enerjik (ses yüksek, hızlı, perde oynak)
                               │
            KIZGIN             │             MUTLU
   olumsuz ────────────────────┼──────────────────── olumlu
   kelimeler                   │                    kelimeler
            ÜZGÜN              │             SAKİN
                               │
                    durgun (ses alçak, yavaş, tonlama düz)
```

```
ses dosyası ─► (isteğe bağlı: müzikten ayır) ─► Whisper ─► zaman damgalı cümleler
                                                             │
     ├─ ses ölçümleri ─► konuşmacının KENDİ normaline göre ne kadar enerjik? ─┐
     ├─ kelimeler ─────► olumlu mu, olumsuz mu? ("değil", "-me" olumsuzluğuyla) ─┼─► birleşik karar
     └─ (isteğe bağlı) ses duygu modeli ─► kızgın / mutlu / üzgün / sakin ─────┘   + güven + uyarı
```

- **Ses ölçümleri kişiye göre değerlendirilir.** Herkesin normal sesi farklıdır. Araç kaydın tamamından o
  konuşmacının olağan ses seviyesini, hızını ve perdesini bulur, her cümleyi buna göre yorumlar.
  Konuşmacı ayırma açıksa bu her konuşmacı için ayrı yapılır.
- **Kelimeler** Türkçe bir sözlükle (internet gerekmez) ya da hazır bir dil modeliyle okunur.
  "Hiç mutlu değilim", "sevmiyorum" gibi olumsuzluklar ters çevrilir.
- **Birleştirme:** her kaynağın görüşü ağırlıklarına göre birleştirilir. Kaynaklar farklı şey söylüyorsa
  (ör. "Harika!" sözü düz ve alçak bir sesle) çıktıda "ses ve kelimeler farklı şey söylüyor" yazar.
  Bu, alaycılığın ya da bastırılmış bir duygunun işareti olabilir.
- Hiçbir duygu ipucu yoksa (kelimeler nötr, model yok) araç uydurmaz; sadece "enerjik" ya da "durgun" der.

**Dürüst not:** Burada sıfırdan dev bir model eğitilmiyor. Hazır modeller (Whisper, isteğe bağlı ses ve metin
modelleri) kullanılıyor, kendi modelinizi isterseniz **ince ayar** ile eğitebiliyorsunuz.

## Kurulum

Python 3.9 veya üstü gerekir.

```bash
git clone https://github.com/Kakeloz/turkce-duygu.git
cd turkce-duygu
pip install -e .                 # temel kurulum
pip install -e ".[arayuz]"       # + tarayıcı arayüzü
pip install -e ".[hepsi]"        # + müzik ayırma, konuşmacı ayırma, arayüz
```

İlk çalıştırmada Whisper modeli internetten otomatik indirilir. mp3/m4a dosyaları için bilgisayarda `ffmpeg` kurulu olmalı.

## Kullanım

**En basit hali** (eğitim gerekmez):
```bash
turkce-duygu analiz kayit.mp3
turkce-duygu analiz kayit.mp3 --json sonuc.json      # sonucu JSON olarak da kaydet
```

**Tarayıcı arayüzü** (dosya yükle ya da mikrofondan kaydet, sonucu tablo olarak gör):
```bash
turkce-duygu arayuz              # sonra tarayıcıda http://127.0.0.1:7860 adresini açın
```
`--paylas` seçeneği herkese açık geçici bir bağlantı oluşturur; başkalarının sesini yükleyecekseniz dikkatli kullanın.

**Daha doğru sonuç için seçenekler:**

| Seçenek | Ne işe yarar |
|---|---|
| `--whisper large-v3-turbo` | Daha doğru yazıya dökme (GPU önerilir). Varsayılan: CPU'da `small`, GPU'da `large-v3-turbo` |
| `--whisper turkce-turbo` | Türkçe için ince ayar yapılmış Whisper (MIT lisanslı topluluk modeli, aşağıya bakın) |
| `--vokal-ayir` | Arka planda müzik varsa (dizi, film, video) önce konuşmayı müzikten ayırır. `pip install -e ".[ayirma]"` gerekir |
| `--konusmaci-ayir` | Kim ne zaman konuştu; her konuşmacının ses normali ayrı hesaplanır. `pip install -e ".[konusmaci]"`, Hugging Face anahtarı ve modelin kullanım şartlarını sizin kabul etmeniz gerekir |
| `--ses-modeli turev-hubert` | Hazır Türkçe ses duygu modeli (lisans uyarısına bakın) |
| `--ses-modeli modeller/benim_modelim` | Kendi eğittiğiniz model |
| `--metin-modeli sifir-atis` | Kelimeleri sözlük yerine çok dilli bir dil modeliyle okur (daha esnek, daha yavaş) |
| `--ipucu "Alaboğa, Eskişehir"` | Whisper'a özel isimleri önceden söyler |
| `--metinsiz` | Whisper kullanmadan, sesi 4 sn'lik parçalara bölerek sadece ses tonuna bakar |
| `--agirliklar "ses_modeli=1,metin_modeli=0.6,cember=0.8"` | Kaynakların karardaki ağırlığı |

**Python içinden:**
```python
from turkce_duygu.analiz import analiz_et
sonuc = analiz_et("kayit.wav")                      # ya da ses_modeli="turev-hubert"
for parca in sonuc["parcalar"]:
    print(parca["metin"], parca.get("duygu_adi"), parca["ses_yorumu"], parca["kelime_yorumu"])
print(sonuc["ozet"])
```

## Whisper'da yapılan iyileştirmeler

- **faster-whisper** ile çalışır (aynı doğrulukta, daha hızlı ve daha az bellek).
- **Kelime zamanları** açık: cümleler duraklama ve noktalama yerlerinden 1,5–8 saniyelik parçalara bölünür,
  böylece her parçada tek bir duygu olma ihtimali artar.
- **Sessizlik filtresi (VAD):** sessiz ve müzikli bölümler Whisper'a hiç gönderilmez.
- **Uydurma metin temizliği:** Whisper sessizlikte "Altyazı M.K.", "abone olmayı unutmayın" gibi
  hiç söylenmemiş cümleler uydurabilir (Barański ve ark., 2025). Bu kalıplar ve aynı sözün art arda
  tekrarlanması ayıklanır, şüpheli parçalar işaretlenir.
- **Müzik ayırma (Demucs):** arka plan müziği konuşmayı bastırıyorsa önce sesi ayırmak hem yazıya dökmeyi
  hem ses ölçümlerini iyileştirir. Müzikli bir YouTube videosuyla yapılan denemede, sesli bulunan kısımların
  oranı %34'ten %57'ye çıktı.

## Hazır modeller ve lisansları

| Kısa ad | Model | Lisans | Not |
|---|---|---|---|
| `sozluk` (varsayılan) | Bu projenin Türkçe duygu sözlüğü | MIT | İnternet gerekmez. Sözlükte olmayan kelimeleri bilmez |
| `sifir-atis` | MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7 | MIT | Türkçe dahil çok dilli; özel eğitim gerektirmez |
| `turev-hubert` | SeaBenSea/hubert-large-turkish-speech-emotion-recognition | Model: Apache-2.0 | ⚠️ TurEV-DB ile eğitilmiş; o verinin lisansı ticari kullanıma izin vermez (CC BY-NC-ND). Ticari işte kullanmadan önce lisansı kontrol edin. Kartındaki %95 doğruluğun hangi test bölmesiyle ölçüldüğü belli değil; 6 oyuncunun canlandırdığı kayıtlarla eğitildiği için günlük konuşmada daha düşük olması beklenir |
| `superb-er` | superb/wav2vec2-base-superb-er | Apache-2.0 | İngilizce kayıtlarla eğitilmiş (IEMOCAP, ~%63 doğruluk); Türkçede sadece kaba bir fikir verir |
| `turkce-turbo` | yusufblbl/faster-whisper-large-v3-turbo-turkish-verasist | MIT | Türkçe ince ayarlı Whisper. Eğitim verisinin etiketleri büyük ölçüde kontrol edilmemiş; kendi kayıtlarınızda normal Whisper ile karşılaştırın |

Ayrıntılar ve kaynaklar: [docs/ARASTIRMA.md](docs/ARASTIRMA.md)

## Ne kadar doğru? (Kendi verinizle ölçün)

Gerçek Türkçe konuşmada başarı **henüz ölçülmedi**. Etiketli birkaç kaydınız varsa ölçmek tek komut:

```bash
turkce-duygu degerlendir veri/etiketler.csv
turkce-duygu degerlendir veri/etiketler.csv --ses-modeli turev-hubert --agirlik-ara --json rapor.json
```

Her kaynağın (ses tonu, kelimeler, ses modeli) ve birleşik kararın doğruluğunu ayrı ayrı yazar.
`--agirlik-ara`, sizin verinizde en iyi sonucu veren ağırlıkları arar. Bulunan ağırlıkları başka
konuşmacıların kayıtlarıyla tekrar kontrol edin, yoksa aynı verinin ezberlenmesine yol açabilir.

CSV'ye isteğe bağlı bir `metin` sütunu eklerseniz Whisper hiç çalışmaz ve ölçüm daha hızlı olur.

## Kendi modelini eğitmek

### Veri biçimi

Bir CSV dosyası hazırlayın (Excel'de de yapılabilir, UTF-8 kaydedin):

```csv
dosya,duygu,konusmaci,metin
sesler/ali_kizgin_01.wav,kizgin,ali,Bunu sana kaç kere söyledim
sesler/ayse_mutlu_07.wav,mutlu,ayse,Sınavı geçtim
```

- `dosya`: ses dosyasının yolu (CSV'nin bulunduğu klasöre göre)
- `duygu`: `kizgin`, `sakin`, `mutlu`, `uzgun` (`angry`, `happy`, `mutluluk`, `öfke` gibi adlar otomatik çevrilir)
- `konusmaci`: kim konuşuyor. **Çok önemli:** verilirse test, modelin eğitimde hiç duymadığı kişilerle yapılır.
  Verilmezse model aynı kişinin sesini ezberleyip yüksek ama yanıltıcı bir doğruluk gösterebilir.
- `metin` (isteğe bağlı): söylenen cümle; sadece `degerlendir` komutunda kullanılır.

Sesler duygu adlı klasörlerdeyse CSV'yi otomatik oluşturabilirsiniz:
```bash
python scripts/klasorden_csv.py "veri_klasoru" veri/etiketler.csv --konusmaci-regex "^([a-z]+)_"
```

### Eğitim

```bash
# Hazır büyük modele ince ayar (GPU ile dakikalar, CPU'da saatler sürebilir)
turkce-duygu egit veri/etiketler.csv --cikti modeller/benim_modelim
turkce-duygu analiz kayit.wav --ses-modeli modeller/benim_modelim

# Hızlı taban çizgisi: sadece ses ölçümlerinden (GPU gerekmez, ~1 dakika)
turkce-duygu egit veri/etiketler.csv --yontem prozodi --cikti modeller/prozodi
turkce-duygu analiz kayit.wav --ses-modeli modeller/prozodi/prozodi_modeli.joblib
```

Faydalı ayarlar: `--temel-model` (varsayılan `facebook/wav2vec2-xls-r-300m`), `--devir 10`, `--grup 8`,
`--kodlayiciyi-dondur` (sadece en üst katman öğrenir; CPU'da hızlı, daha az doğru).

Veri üç parçaya bölünür: **eğitim**, en iyi deviri seçmek için **doğrulama** ve en sonda bir kez
ölçülen **test**. Sonuçlar `sonuclar.json` dosyasına yazılır (doğruluk, makro F1, karışıklık matrisi).

### Kodun çalıştığını denemek (internet ve gerçek veri olmadan)

```bash
python scripts/sentetik_veri_uret.py deneme_veri          # 288 YAPAY ses üretir
python scripts/kucuk_deneme_modeli.py deneme_temel        # küçük, rastgele bir model kurar
turkce-duygu egit deneme_veri/etiketler.csv --yontem prozodi --cikti deneme/prozodi
pytest -q
```
Yapay seslerle yapılan denemeler sadece **kodun doğru çalıştığını** gösterir; yapay sesler gerçek insan
konuşması değildir ve gerçek Türkçe konuşmadaki başarı hakkında hiçbir şey söylemez.

## Neler test edildi, neler edilmedi?

- ✅ 33 otomatik test: sözlük ve olumsuzluk, ses ölçümlerinin yönü, birleştirme, uydurma metin filtresi,
  cümle bölme, konuşmacı eşleme, arayüzün kurulması, Türkçe HuBERT yapısındaki modellerin yüklenmesi.
- ✅ Yapay test sesinde uçtan uca analiz ve tarayıcı arayüzü.
- ❌ Henüz denenmedi: gerçek Türkçe konuşmada doğruluk, hazır modellerin (Türkçe HuBERT, sıfır-atış dil modeli,
  Türkçe Whisper) gerçek ağırlıklarla çalışması, Demucs ve pyannote. Bunlar geliştirme ortamımızdan
  Hugging Face'e erişilemediği için denenemedi. Sorun görürseniz lütfen bir "Issue" açın.

## Sınırlar

- Duygu kişiden kişiye, kültürden kültüre değişir; araç kesin yargı değil, tahmin verir. İnsanlar hakkında
  önemli kararlar (işe alım, sağlık, güvenlik) için kullanmayın.
- Sözlük sadece bildiği kelimeleri tanır; argo, ironi ve bağlam kaçabilir.
- Kısa (1 saniyenin altındaki) parçalarda ses ölçümleri güvenilir değildir.
- Başkalarının sesini kaydetmeden ve analiz etmeden önce izinlerini alın.

## Türkçe veri setleri

- **TurEV-DB:** 6 kişi, 1.735 kayıt, 4 duygu. Açıkça indirilebilir ama lisansı ticari olmayan ve
  değiştirilmemiş kullanıma izin veriyor (CC BY-NC-ND 4.0). **Ses dosyalarını bu depoya koymayın.**
- **Oflazoğlu ve Yıldırım (2011):** 5.304 film kesiti, 6 duygu; yazarlardan izinle.

## Yol haritası

- [x] Whisper + duygu + ses ölçümleri birleşik analiz (Türkçe)
- [x] İnce ayar ve hafif prozodi modeli eğitimi
- [x] Ses tonu + kelimeleri birlikte değerlendiren karar ("Harika!" sözü ile düz ton çelişkisini yakalar)
- [x] Eğitim gerektirmeyen varsayılan mod
- [x] Basit web arayüzü (dosya yükle, sonucu gör)
- [x] Kendi verinizle doğruluk ölçme komutu
- [ ] Gerçek Türkçe konuşmada ölçülmüş ilk sonuçların paylaşılması
- [ ] **Açık lisanslı Türkçe duygu veri seti:** gönüllülerin kendi sesini kaydedip bağışlayabileceği basit bir site
- [ ] Sözlüğün büyütülmesi (topluluk katkısıyla)
- [ ] Nötr, korku, şaşkınlık gibi yeni duygular
- [ ] İngilizce desteği (topluluk yardımıyla)

## Katkıda bulunmak

Her türlü katkıya açığız: Türkçe duygulu kayıt bağışı, sözlüğe kelime ekleme, etiketleme, kod, çeviri,
hata bildirimi. Bir "Issue" açmanız yeterli. Sözlük `turkce_duygu/metin_duygu.py` dosyasındadır.

## Lisans

Kod **MIT Lisansı** ile açıktır: herkes kullanabilir, değiştirebilir, ticari işlerde de kullanabilir;
tek şart lisans ve telif notunun korunmasıdır. Ayrıntı: [LICENSE](LICENSE)

Not: Bu lisans sadece **kod** için geçerlidir. İndirilen hazır modeller ve veri setleri kendi lisanslarına tabidir
(yukarıdaki tabloya bakın).
