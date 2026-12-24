# Ay Sonu ton modeli

Seslendirme repliğinde istenen tonun duyulup duyulmadığını ölçen iki küçük model. Son eğitim: 24 Aralık 2026.

- **Veri:** 41 projeden 898 replik, 801'i etiketli. Sesler yapay (Gemini TTS); etiket, repliğe yazılan oyunculuk notundan gelir. Yani model gerçek insan duygusunu değil, *istenen tonu* öğrenir.
- **Girdi:** 10 prozodi ölçüsü ve `facebook/wav2vec2-xls-r-300m` gömmesi (2048 boyut), ikisi de aynı projede aynı sesin ortancasına göre fark olarak.
- Replik metinleri, sesler ve ham ölçümler depoda yoktur.

| Dosya | İş |
|---|---|
| `yayin/uzman.joblib` | Fısıltı ve bağırma dedektörleri (`direktif.py` bunu kullanır) |
| `yayin/ton_modeli.joblib` | 8 tonlu deneme modeli |

## Sonuçlar (modelin görmediği projelerde)

| Ölçü | Sonuç |
|---|---|
| Fısıltı AUC (gömme) | 0,75 (%95 aralık 0,68-0,81) |
| Bağırma AUC (gömme) | 0,71 (0,63-0,78) |
| 8 ton doğruluğu (gömme / birleşik) | %28 / %27; en sık tonu söylemek: %26 |

**8 tonlu model pratikte işe yaramaz**, taban çizgisini ancak geçiyor. Kuru, sıcak, kırgın, heyecanlı gibi tonlar bu veriyle güvenilir ayrılmıyor. Yalnız fısıltı ve bağırma işareti kullanılabilir; son karar kulaktadır.

## Kullanım

```bash
set AY_SONU_KOK=<proje klasörlerinin yolu>
python ay_sonu/direktif.py <proje>
```

Yeniden eğitim: `topla.py`, `olc.py prozodi`, `olc.py`, `egit.py`, `uzman.py` (bu sırayla).

`.joblib` dosyaları pickle tabanlıdır, yalnız güvendiğiniz kaynaktan yükleyin. scikit-learn 1.10.0 ile kaydedildi.
