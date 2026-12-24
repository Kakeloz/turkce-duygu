# Araştırma notları: Türkçe sesten duygu tanıma

*16 Aralık 2026 itibarıyla. Lisansları kullanmadan önce kaynağından tekrar kontrol edin.*

## Türkçe veri setleri

| Veri seti | İçerik | Nasıl alınır | Lisans | Bu projede kullanılabilir mi? |
|---|---|---|---|---|
| **TurEV-DB** (Canpolat, Ormanoğlu, Zeyrek, 2020) | 1.735 kayıt, 6 amatör oyuncu (3 kadın, 3 erkek), 82 kelime; 4 duygu: kızgın, sakin, mutlu, üzgün. Mono WAV, 44,1 kHz | GitHub'da açık: `Xeonen/TurEV-DB` deposundaki `Sound Source` klasörü | README'de **CC BY-NC-ND 4.0** (ticari kullanım yok, değiştirilmiş hali dağıtılamaz). Depo kenar çubuğunda GPL-3.0 da görünüyor; çelişkili, LICENSE dosyası kontrol edilmeli | Kendi bilgisayarınızda, ticari olmayan deneme ve araştırma için evet. **Ses dosyalarını kendi deponuza koymayın.** Bu veriyle eğitilen modeli paylaşmak "değiştirilmiş eser" sayılabilir; paylaşmadan önce yazarlara sormak en güvenlisi |
| **Oflazoğlu ve Yıldırım (2011)** "Turkish emotional speech database" | 5.304 kayıt, 55 Türk filminden; 6 duygu: mutlu, şaşkın, üzgün, kızgın, korku, nötr | Sadece yazarlardan izinle | Belirtilmemiş | İzin alınırsa; dağıtım şartı yazarlara sorulmalı |
| **BUEMODB** (Boğaziçi Üniversitesi Türkçe Duygulu Konuşma Veritabanı; Kaya ve ark., 2014) | Oyuncu kayıtları, temel duygular (ayrıntılar doğrulanmadı) | Açık indirme bağlantısı bulunamadı; yazarlarla iletişim gerekiyor | Doğrulanmadı | Yazarların izniyle |

Sonuç: Türkçede **serbestçe yeniden dağıtılabilen** büyük bir duygulu ses veri seti henüz yok. Bu yüzden
projenin uzun vadeli en değerli katkısı, gönüllülerden açık lisansla (CC BY 4.0 ya da CC0) toplanacak
bir Türkçe duygu veri seti olabilir (README'deki yol haritasına bakın).

## Hazır modeller

| Model | Ne yapıyor | Lisans | Not |
|---|---|---|---|
| **emotion2vec+ (base / large)** | Çok dilli konuşma duygu modeli; 9 sınıf (kızgın, iğrenme, korku, mutlu, nötr, diğer, üzgün, şaşkın, bilinmiyor) | "model-license" (FunASR lisansı, Apache-2.0 değil); kullanmadan önce okunmalı | `funasr` paketiyle çalışır. Türkçe için ayrıca test edilmeli |
| **SeaBenSea/hubert-large-turkish-speech-emotion-recognition** | TurEV-DB ile eğitilmiş HuBERT; 4 sınıf | Model kartında Apache-2.0 | Kartta %95 doğruluk yazıyor ama test bölmesi belirtilmemiş; aynı konuşmacılar hem eğitimde hem testteyse bu sayı iyimserdir. Yazarın kendi sınıfıyla (`HubertForSpeechClassification`: ortalama alma + iki katmanlı sınıflandırıcı, SeaBenSea/HuBERT-SER deposu, Apache-2.0) kaydedilmiş; v0.2'den itibaren bu araç bu yapıyı tanıyıp yükler (`--ses-modeli turev-hubert`). Ayrıca NC-ND lisanslı veriyle eğitildiği için lisans durumu belirsiz |
| **facebook/wav2vec2-xls-r-300m** | 128 dilde (Türkçe dahil) önceden eğitilmiş konuşma modeli, duygu bilmez | Apache-2.0 | Bu projenin ince ayar için **varsayılan** temel modeli |
| **facebook/hubert-large-ll60k**, **microsoft/wavlm-large** | İngilizce ağırlıklı güçlü konuşma modelleri | MIT / Apache-2.0 (kartlardan kontrol edin) | Duygu işlerinde iyi sonuç verir; Türkçe için XLS-R ile karşılaştırılmalı |
| **openai/whisper-small / medium** kodlayıcısı | Whisper'ın "dinleyen" kısmı | MIT | `--temel-model openai/whisper-small` ile denenebilir |

## Duygu sesten nasıl anlaşılır?

- **İki eksen:** Duygu araştırmalarında yaygın kullanılan Russell'ın "duygu çemberi"nde her duygu iki
  sayıyla tarif edilir: **enerji** (uyarılmışlık: sakin ↔ heyecanlı) ve **değerlik** (olumsuz ↔ olumlu).
  Kızgınlık = olumsuz + enerjik, mutluluk = olumlu + enerjik, üzüntü = olumsuz + durgun, sakinlik = olumlu + durgun.
- **Ses tonu enerjiyi, kelimeler değerliği daha iyi gösterir.** Atmaja ve Akagi (2022) ses ve metni birlikte
  kullanan çalışmalarda, akustik özelliklerin enerji/baskınlık tahmininde, metnin ise değerlik tahmininde
  daha başarılı olduğunu buldu. Karadoğan ve Larsen (2012) da benzer sonuca varmıştı. Bu projedeki
  birleştirme bu bulguya dayanıyor: ses ölçümleri enerjiyi, kelimeler değerliği belirliyor.
- **Ses ölçümleri kişiye göre normalize edilmeli.** Kadın ve erkek, genç ve yaşlı konuşmacıların perde ve
  ses seviyesi çok farklıdır; "yüksek ses" ancak o kişinin normaline göre anlamlıdır. Bu yüzden araç her
  konuşmacının kayıttaki ortanca (medyan) değerlerini taban alır. Kayıt çok kısaysa (3 parçadan az)
  genel ortalamalarla ve daha temkinli karar verir.
- **Enerjiyi gösteren ölçümler:** ses şiddeti (dB), perde (Hz, yarım ton farkı), perdenin ne kadar oynadığı,
  konuşma hızı (hece/sn), duraklama oranı. Ağırlıklar ve ölçekler `turkce_duygu/birlestirme.py` dosyasında;
  gerçek Türkçe veriyle ayarlanmaları gerekiyor (`turkce-duygu degerlendir --agirlik-ara`).
- **Birleştirme yöntemi:** Her kaynağın (ses tonu, kelimeler, isteğe bağlı ses modeli) olasılıkları ağırlıklı
  geometrik ortalamayla birleştirilir (olasılıkların logaritmasının ağırlıklı toplamı). Hiçbir kaynağın tek
  başına bir duyguyu tamamen silmemesi için her olasılığa %3'lük bir taban konur. Kaynakların en olası
  duyguları farklıysa çıktı bunu belirtir.

## İlk ölçüm: TurEV-DB (24 Aralık 2026)

XLS-R 300M'nin 18. katmanından alınan gömmeler + lojistik regresyon (`--yontem gomme`), 1.735 klip, 6 konuşmacı,
her konuşmacı sırayla dışarıda. Konuşmacının kendi ortalamasını çıkarmanın ("kişi düzeltmesi") etkisi:

| Sınıflandırıcı | Karışık duygulu, 12 klip | Tek duygulu, 12 klip |
|---|---|---|
| Ham gömme | %60 | %63 |
| Sadece kişi düzeltmeli | %68 | **%24** (şans düzeyi) |
| Yarı yarıya karışım (kullanılan) | %66 | %55 |

Sütunlar, dışarıda bırakılan kişinin rastgele seçilen kliplerinden oluşan kısa "kayıtların" ortalamasıdır.
Kişi düzeltmesi tek başına daha yüksek görünür ama kişi baştan sona aynı duyguyla konuşuyorsa o duyguyu siler.
Aynı sorun, konuşmacının ortancasını taban alan ses tonu ölçümlerinde (`birlestirme.py`) de beklenir.
Katman ve karışım oranı aynı veriye bakılarak seçildiği için sayılar biraz iyimser olabilir.

## Whisper nasıl iyileştirildi?

| Sorun | Çözüm | Kaynak |
|---|---|---|
| Sessizlikte ve müzikte uydurma cümleler ("Altyazı M.K.", "abone olun") | Sessizlik filtresi (VAD), `hallucination_silence_threshold`, şüpheli parçaların (yüksek "konuşma yok" olasılığı + düşük güven, ya da aşırı tekrar) işaretlenmesi, bilinen kalıpların ayıklanması | Barański ve ark. 2025, "Investigation of Whisper ASR Hallucinations Induced by Non-Speech Audio" (arXiv 2501.11378). Makaledeki kalıp listesi İngilizce; Türkçe kalıplar bizim tahminimizdir, gerçek kayıtlarla genişletilmeli |
| Bir hatanın sonraki cümlelere yayılması, sonsuz tekrar | `condition_on_previous_text=False`, tekrar temizleme | faster-whisper belgeleri |
| Whisper'ın 30 saniyelik parçaları duygu için çok uzun | Kelime zamanlarıyla duraklama ve noktalama yerlerinden 1,5–8 sn'lik bölme | — |
| Arka plan müziği | Demucs (htdemucs) ile konuşmayı ayırma | Demucs, MIT; kullanıcının müzikli bir videoda yaptığı denemede sesli oran 0,34 → 0,57 |
| Türkçe doğruluk | Türkçe ince ayarlı Whisper modelleri (aşağıda) | Model kartları |

Türkçe Whisper modelleri:

| Model | Lisans | Bildirilen sonuç | Not |
|---|---|---|---|
| openai/whisper-large-v3-turbo | MIT | — | Varsayılan GPU modeli; large-v3'e yakın doğruluk, çok daha hızlı |
| selimc/whisper-large-v3-turbo-turkish | MIT | Common Voice 17 Türkçe'de WER 18,9 | Transformers biçiminde; faster-whisper için CTranslate2'ye çevrilmesi gerekir |
| yusufblbl/faster-whisper-large-v3-turbo-turkish-verasist | MIT | Ana modelin kendi doğrulama setinde WER 7,59 (temel 11,99) | Hazır CTranslate2 biçimi (`--whisper turkce-turbo`). Eğitim verisinin etiketlerinin çoğu elle kontrol edilmemiş; bu dönüştürülmüş sürüm ayrıca ölçülmemiş |

## Kelimelerden duygu: Türkçe metin modelleri

| Model | Lisans | Not |
|---|---|---|
| Bu projenin sözlüğü (`sozluk`) | MIT | yaklaşık 460 kök, kelime ve deyim; 11 ince duygu (korku, iğrenme, sevgi, şaşkınlık, olumsuz olay dahil); ek ve sözcükle olumsuzluk, "hiç bu kadar ...mamıştım" yapısı, soru, "ama", sebep (-dan/-den), ironi, emoji, pekiştirme. İnternet gerekmez. Örnek cümlelerle ölçüm: `ornekler/metin_ornekleri.md` |
| MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7 (`sifir-atis`) | MIT | Türkçe XNLI doğruluğu 0,792. "Bu metinde öfke duygusu var." gibi cümlelerle sıfır-atış sınıflandırma |
| BurakshDev/berturk-turkish-emotion-8class | CC BY-NC 4.0 | TREMO + GoEmotions TR ile eğitilmiş, makro F1 0,811. Ticari kullanıma kapalı; `--metin-modeli` ile elle seçilebilir |
| zafercavdar/distilbert-base-turkish-cased-emotion | Belirtilmemiş | Makine çevirisi tweetlerle eğitilmiş, 6 duygu. Lisansı belli olmadığı için varsayılan yapılmadı |

### Sözlük ile dil modelini birlikte kullanmak

Çok dilli dil modelleri bağlamı iyi okur ama Türkçe eklerle yapılan olumsuzlukta ("sevmiyorum",
"mutlu olamadım") ve ironide sık yanılır; sözlük ise kelimeyle söylenmeyen duyguyu kaçırır. Bu yüzden
`--metin-modeli sifir-atis` (ya da bir Hugging Face adı) seçildiğinde araç ikisini birlikte kullanır
(`KarmaMetinModeli`): ikisinin olasılıkları ortalanır, sözlük bir cümlede olumsuzluk ya da ironi bulduysa
onun sözü iki kat ağır basar. Model indirilemez ya da bir cümlede hata verirse sözlükle devam edilir.

## Ek ses duygu modelleri

| Model | Lisans | Not |
|---|---|---|
| superb/wav2vec2-base-superb-er (`superb-er`) | Apache-2.0 | İngilizce IEMOCAP, 4 sınıf, ~%63 doğruluk |
| audeering/wav2vec2-large-robust-12-ft-emotion-msp-dim | CC BY-NC-SA 4.0 | Enerji/değerlik/baskınlık sayısal tahmini; ticari kullanıma kapalı, eklenmedi |
| pyannote/speaker-diarization-3.1 | MIT (model), kullanım şartları kabulü gerekir | Konuşmacı ayırma için (`--konusmaci-ayir`) |

## Kaynaklar

- TurEV-DB makalesi: https://aclanthology.org/2020.sltu-1.52/
- TurEV-DB deposu: https://github.com/Xeonen/TurEV-DB
- Dil bazında duygu veri setleri listesi: https://aaivu.github.io/KuralHub/languages/turkish.html
- Boğaziçi veritabanı protokol makalesi: https://webspace.science.uu.nl/~salah006/kaya14siu.pdf
- Oflazoğlu veri seti: https://openaccess.mku.edu.tr/items/8c678a05-8ccc-48a4-8636-86ad252d3b2e
- emotion2vec+: https://huggingface.co/emotion2vec/emotion2vec_plus_base
- Türkçe HuBERT duygu modeli: https://huggingface.co/SeaBenSea/hubert-large-turkish-speech-emotion-recognition
- Atmaja ve Akagi (2022), ses ve metin birleşimiyle boyutsal duygu tanıma: https://arxiv.org/abs/2210.14495
- Barański ve ark. (2025), Whisper uydurmaları: https://arxiv.org/abs/2501.11378
- Türkçe HuBERT'in sınıflandırıcı kodu: https://github.com/SeaBenSea/HuBERT-SER
- Çok dilli sıfır-atış modeli: https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7
- Türkçe Whisper: https://huggingface.co/selimc/whisper-large-v3-turbo-turkish
- Türkçe Whisper (CTranslate2): https://huggingface.co/yusufblbl/faster-whisper-large-v3-turbo-turkish-verasist
- Türkçe metin duygu modelleri: https://huggingface.co/BurakshDev/berturk-turkish-emotion-8class , https://huggingface.co/zafercavdar/distilbert-base-turkish-cased-emotion
- İngilizce ses duygu modeli: https://huggingface.co/superb/wav2vec2-base-superb-er
- faster-whisper: https://github.com/SYSTRAN/faster-whisper
- Demucs: https://github.com/facebookresearch/demucs
