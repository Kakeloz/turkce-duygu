# Araştırma notları: Türkçe duygulu ses verileri ve hazır modeller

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
| **SeaBenSea/hubert-large-turkish-speech-emotion-recognition** | TurEV-DB ile eğitilmiş HuBERT; 4 sınıf | Model kartında Apache-2.0 | Kartta %95 doğruluk yazıyor ama test bölmesi belirtilmemiş; aynı konuşmacılar hem eğitimde hem testteyse bu sayı iyimserdir. Yazarın kendi sınıfıyla kaydedildiği için bu araçta doğrudan yüklenmeyebilir (araç bunu fark edip uyarı verir). Ayrıca NC-ND lisanslı veriyle eğitildiği için lisans durumu belirsiz |
| **facebook/wav2vec2-xls-r-300m** | 128 dilde (Türkçe dahil) önceden eğitilmiş konuşma modeli, duygu bilmez | Apache-2.0 | Bu projenin ince ayar için **varsayılan** temel modeli |
| **facebook/hubert-large-ll60k**, **microsoft/wavlm-large** | İngilizce ağırlıklı güçlü konuşma modelleri | MIT / Apache-2.0 (kartlardan kontrol edin) | Duygu işlerinde iyi sonuç verir; Türkçe için XLS-R ile karşılaştırılmalı |
| **openai/whisper-small / medium** kodlayıcısı | Whisper'ın "dinleyen" kısmı | MIT | `--temel-model openai/whisper-small` ile denenebilir |

## Kaynaklar

- TurEV-DB makalesi: https://aclanthology.org/2020.sltu-1.52/
- TurEV-DB deposu: https://github.com/Xeonen/TurEV-DB
- Dil bazında duygu veri setleri listesi: https://aaivu.github.io/KuralHub/languages/turkish.html
- Boğaziçi veritabanı protokol makalesi: https://webspace.science.uu.nl/~salah006/kaya14siu.pdf
- Oflazoğlu veri seti: https://openaccess.mku.edu.tr/items/8c678a05-8ccc-48a4-8636-86ad252d3b2e
- emotion2vec+: https://huggingface.co/emotion2vec/emotion2vec_plus_base
- Türkçe HuBERT duygu modeli: https://huggingface.co/SeaBenSea/hubert-large-turkish-speech-emotion-recognition
