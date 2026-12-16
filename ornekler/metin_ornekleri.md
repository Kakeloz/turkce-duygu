# Metinden duygu: örnek cümleler ve sonuçlar

Metin modeli: `sozluk` · bu dosya `python scripts/metin_ornekleri.py` ile yeniden üretilir.

Araç her cümle için dört duygudan birini (kızgın, mutlu, üzgün, sakin) seçer. İki duygu birbirine çok yakınsa sadece yönü söyler: **olumsuz** (kızgın ya da üzgün) ya da **olumlu** (mutlu ya da sakin). Duygu ipucu bulamazsa **duygu yok** der; tahmin uydurmaz.

Doğru sayma kuralı: "olumsuz" beklenen cümlede kızgın ya da üzgün demek doğrudur. "Mutlu" beklenen cümlede sadece "olumlu" demek yanlış sayılır.

## Özet

| Küme | Sonuç | Not |
|---|---|---|
| Kontrol cümleleri (`metin_kontrol.csv`) | 29/30 doğru (%97) | Kurallar değiştirilmeden ÖNCE yazıldı. Ölçümden sonra sadece iki yaygın deyim ("moralim bozuk", "çıldıracağım") eklendi. Gerçek başarıya en yakın sayı budur. |
| Zor cümleler (`metin_zor.csv`) | 14/30 doğru (%47) | Kurallar yazıldıktan SONRA, bilerek zor seçildi: duygu kelimesi geçmeyen cümleler, ironi, günlük konuşma. İlk ölçümde 30'da 12 doğruydu; sonra sadece "hiç bu kadar ...mamıştım" yapısı düzeltildi (2 cümle). Aracın nerede zorlandığını gösterir. |
| Geliştirme cümleleri (`metin_gelistirme.csv`) | 56/56 doğru (%100) | Kurallar bu cümlelere bakılarak yazıldı, bu yüzden sonuç olduğundan iyi görünür. Her kuralın çalıştığını göstermek için var, başarı ölçüsü değildir. |

Önceki sürüm (v0.2) aynı kümelerde: geliştirme 56'da 35, kontrol 30'da 18 doğruydu.

**Gerçek konuşmada** sözler Whisper ile yazıya dökülür ve yazım hataları olabilir; ayrıca karar ses tonuyla birleştirilir. Bu sayılar sadece yazılı cümleler içindir.

## Kontrol cümleleri: 29/30 doğru (%97)

Kurallar değiştirilmeden ÖNCE yazıldı. Ölçümden sonra sadece iki yaygın deyim ("moralim bozuk", "çıldıracağım") eklendi. Gerçek başarıya en yakın sayı budur.

| | Cümle | Beklenen | Aracın kararı | Neden |
|---|---|---|---|---|
| ✗ | Sınavdan yüz aldım, inanamıyorum! | Mutlu | nötr | nötr: "inanamıyorum" şaşkınlık |
| ✓ | Bu adam beni deli ediyor. | Kızgın | Kızgın | öfke: "deli ediyor" öfke |
| ✓ | Köpeğimiz öldü, çok üzgünüz. | Üzgün | Üzgün | üzüntü: "öldü" üzüntü; "üzgünüz" üzüntü (pekiştirilmiş) |
| ✓ | Çayımı içiyorum, kafam rahat. | Sakin | Sakin | sakinlik: "kafam rahat" sakinlik |
| ✓ | Otobüs dokuzda kalkıyor. | duygu yok | duygu yok | duygu ipucu yok |
| ✓ | Hiç iyi hissetmiyorum. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "iyi" olumlu → olumsuz (olumsuzluk) |
| ✓ | Mutsuz değilim aslında. | olumlu | olumlu | olumlu (mutlu ya da sakin): "mutsuz" üzüntü yok (olumsuzluk) |
| ✓ | Sabrımı taşırma! | Kızgın | Kızgın | öfke: "sabrımı taşırma" öfke |
| ✓ | Yüreğim parçalandı. | Üzgün | Üzgün | üzüntü: "yüreğim parçalandı" üzüntü |
| ✓ | Ne kadar güzel bir sürpriz, çok sevindim! | Mutlu | Mutlu | sevinç: "güzel" sevinç (pekiştirilmiş); "sürpriz" sevinç; "sevindim" sevinç (pekiştirilmiş) |
| ✓ | Panik yok, her şey kontrol altında. | Sakin | Sakin | sakinlik: "panik" korku yok (olumsuzluk); "kontrol altında" sakinlik |
| ✓ | Bravo, yine geç kaldılar, tam da bunu bekliyordum. | Kızgın | Kızgın | öfke: "bravo" sevinç → öfke (ironi olabilir); "geç kaldılar" olumsuz olay |
| ✓ | Film güzeldi ama sonu çok kötüydü. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "güzeldi" sevinç; "kötüydü" olumsuz (pekiştirilmiş, "ama"dan sonra) |
| ✓ | Ah, keşke orada olsaydım. | Üzgün | Üzgün | üzüntü: "ah" üzüntü; "keşke" üzüntü |
| ✓ | Kafam bozuldu, kimseyle konuşmak istemiyorum. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "bozuldu" olumsuz olay; "istemiyorum" olumsuz |
| ✓ | Sevinçten havalara uçtum. | Mutlu | Mutlu | sevinç: "sevinçten" sevinç; "havalara uçtum" sevinç |
| ✓ | Çok sinir bozucu bir gün. | Kızgın | Kızgın | öfke: "sinir bozucu" öfke (pekiştirilmiş) |
| ✓ | Yalnız kaldım, kimsem yok. | Üzgün | Üzgün | üzüntü: "yalnız kaldım" üzüntü; "kimsem yok" üzüntü |
| ✓ | Merak etme, ben iyiyim. | olumlu | Sakin | sakinlik: "merak etme" sakinlik; "iyiyim" olumlu |
| ✓ | Sence bu doğru mu? | duygu yok | duygu yok | duygu ipucu yok (sadece soru) |
| ✓ | Tadı berbattı, iğrenç bir şeydi. | olumsuz | Kızgın | öfke, özellikle iğrenme: "berbattı" olumsuz; "iğrenç" iğrenme |
| ✓ | Ellerine sağlık, çok lezzetli olmuş. | Mutlu | Mutlu | sevinç: "ellerine sağlık" sevinç; "lezzetli" sevinç (pekiştirilmiş) |
| ✓ | Yeter be, sustur şunu! | Kızgın | Kızgın | öfke: "yeter" öfke; "sustur" öfke |
| ✓ | Gözyaşlarımı tutamadım. | Üzgün | Üzgün | üzüntü: "gözyaşlarımı" üzüntü |
| ✓ | Huzur içindeyim. | Sakin | Sakin | sakinlik: "huzur" sakinlik |
| ✓ | Bu kadarı da fazla, çıldıracağım! | Kızgın | Kızgın | öfke: "çıldıracağım" öfke |
| ✓ | Pek iyi değil durumu. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "iyi" olumlu → olumsuz (olumsuzluk) |
| ✓ | Oley, yarın tatil! | Mutlu | Mutlu | sevinç: "oley" sevinç |
| ✓ | Moralim çok bozuk. | Üzgün | Üzgün | üzüntü: "moralim çok bozuk" üzüntü |
| ✓ | Hiç korkmadım, her şey yolundaydı. | Sakin | Sakin | sakinlik: "korkmadım" korku yok (olumsuzluk); "her şey yolundaydı" sakinlik |

Türe göre:

| Tür | Doğru |
|---|---|
| deyim | 8/8 |
| duygusuz | 1/1 |
| düz | 9/10 |
| ironi | 1/1 |
| karışık | 1/1 |
| olumsuzluk | 5/5 |
| soru | 1/1 |
| ünlem | 3/3 |

## Zor cümleler: 14/30 doğru (%47)

Kurallar yazıldıktan SONRA, bilerek zor seçildi: duygu kelimesi geçmeyen cümleler, ironi, günlük konuşma. İlk ölçümde 30'da 12 doğruydu; sonra sadece "hiç bu kadar ...mamıştım" yapısı düzeltildi (2 cümle). Aracın nerede zorlandığını gösterir.

| | Cümle | Beklenen | Aracın kararı | Neden |
|---|---|---|---|---|
| ✗ | Üç gündür evden çıkmadım, kimseyle konuşmak gelmiyor içimden. | Üzgün | duygu yok | duygu ipucu yok |
| ✗ | Bir daha bana böyle bir şey yaparsan görürsün. | Kızgın | duygu yok | duygu ipucu yok |
| ✗ | Nihayet bitti, şimdi biraz uzanacağım. | Sakin | duygu yok | duygu ipucu yok |
| ✗ | Yarın düğünüm var, gece uyuyamadım heyecandan. | Mutlu | duygu yok | duygu ipucu yok |
| ✗ | Aferin sana, çok akıllıca bir hareket oldu gerçekten. | Kızgın | Mutlu | sevinç: "aferin" sevinç |
| ✗ | tamam tamam anladım uzatma | Kızgın | Sakin | sakinlik: "tamam" sakinlik; "tamam" sakinlik; "anladım" sakinlik |
| ✗ | vallahi çok iyi ya ne diyeyim | Mutlu | olumlu | olumlu (mutlu ya da sakin): "iyi" olumlu (pekiştirilmiş) |
| ✓ | yuh artık bu kadar da olmaz | Kızgın | Kızgın | öfke: "yuh" öfke |
| ✗ | ya boşver ya hiç önemli değil | Sakin | duygu yok | duygu ipucu yok |
| ✗ | Kimse beni anlamıyor. | Üzgün | duygu yok | duygu ipucu yok |
| ✓ | Hayatımın en güzel günü bugün. | Mutlu | Mutlu | sevinç: "güzel" sevinç (pekiştirilmiş) |
| ✗ | İşten çıkarıldım, ne yapacağımı bilmiyorum. | Üzgün | duygu yok | duygu ipucu yok |
| ✓ | Sonuçları bekliyorum, elim ayağım titriyor. | olumsuz | Üzgün | üzüntü, özellikle korku: "titriyor" korku |
| ✗ | Bu fiyatlar ne böyle, soygun resmen! | Kızgın | duygu yok | duygu ipucu yok |
| ✗ | Annemle barıştık, içim ferahladı. | olumlu | duygu yok | duygu ipucu yok |
| ✓ | Fena halde canım sıkıldı. | Üzgün | Üzgün | üzüntü: "fena" olumsuz; "canım sıkıldı" üzüntü |
| ✗ | Gülsem mi ağlasam mı bilemedim. | olumsuz | duygu yok | duygu ipucu yok (sadece soru) |
| ✗ | Benim suçum değil ki! | Kızgın | duygu yok | duygu ipucu yok |
| ✓ | Ne mutlu bana. | Mutlu | Mutlu | sevinç: "mutlu" sevinç |
| ✓ | Hiç bu kadar eğlenmemiştim. | Mutlu | Mutlu | sevinç: "eğlenmemiştim" sevinç (pekiştirilmiş, "hiç bu kadar" yapısı) |
| ✓ | Keşke hiç tanışmasaydık. | Üzgün | Üzgün | üzüntü: "keşke" üzüntü |
| ✓ | Sakin olmaya çalışıyorum ama çok zor. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "sakin" sakinlik; "zor" olumsuz (pekiştirilmiş, "ama"dan sonra) |
| ✓ | Telefon bozuldu ama yenisini aldım, şimdi daha iyi. | olumlu | olumlu | olumlu (mutlu ya da sakin): "bozuldu" olumsuz olay; "iyi" olumlu ("ama"dan sonra) |
| ✓ | Sevmediğim tek şey kalabalık. | duygu yok | duygu yok | duygu ipucu yok |
| ✓ | Kızım okula başladı, çok gururluyum. | Mutlu | Mutlu | sevinç: "gururluyum" sevinç (pekiştirilmiş) |
| ✗ | Allah'ım bu ne şans, yine sıfır çektim. | Kızgın | duygu yok | duygu ipucu yok |
| ✓ | Uzun zamandır böyle huzurlu hissetmemiştim. | Sakin | Sakin | sakinlik: "huzurlu" sakinlik ("hiç bu kadar" yapısı) |
| ✓ | Seninle gurur duyuyorum. | Mutlu | Mutlu | sevinç: "gurur" sevinç |
| ✓ | Of ki ne of, bitmedi bu iş. | Kızgın | Kızgın | öfke: "of" öfke; "of" öfke |
| ✗ | Toplantıda kimse fikrimi sormadı, değersiz hissettim. | Üzgün | duygu yok | duygu ipucu yok |

Türe göre:

| Tür | Doğru |
|---|---|
| deyim | 3/4 |
| düz | 3/3 |
| günlük | 2/5 |
| ironi | 0/2 |
| karışık | 2/4 |
| olumsuzluk | 3/3 |
| örtük | 1/9 |

## Geliştirme cümleleri: 56/56 doğru (%100)

Kurallar bu cümlelere bakılarak yazıldı, bu yüzden sonuç olduğundan iyi görünür. Her kuralın çalıştığını göstermek için var, başarı ölçüsü değildir.

| | Cümle | Beklenen | Aracın kararı | Neden |
|---|---|---|---|---|
| ✓ | Bugün terfi aldım, çok mutluyum! | Mutlu | Mutlu | sevinç: "mutluyum" sevinç (pekiştirilmiş) |
| ✓ | Bıktım artık bu yalanlardan! | Kızgın | Kızgın | öfke: "bıktım" öfke; "yalanlardan" olumsuz |
| ✓ | Annemi çok özledim, hiç aklımdan çıkmıyor. | Üzgün | Üzgün | üzüntü: "özledim" üzüntü (pekiştirilmiş) |
| ✓ | Her şey yolunda, merak etme. | Sakin | Sakin | sakinlik: "her şey yolunda" sakinlik; "merak etme" sakinlik |
| ✓ | Yarın saat üçte toplantı var. | duygu yok | duygu yok | duygu ipucu yok |
| ✓ | Hiç mutlu değilim. | Üzgün | Üzgün | üzüntü: "mutlu" sevinç → üzüntü (olumsuzluk) |
| ✓ | Kızgın değilim, sadece yorgunum. | Üzgün | Üzgün | üzüntü: "kızgın" öfke yok (olumsuzluk); "yorgunum" üzüntü |
| ✓ | Bu işi hiç sevmiyorum. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "sevmiyorum" sevgi → olumsuz (olumsuzluk) |
| ✓ | Tepem attı, kimse beni dinlemiyor! | Kızgın | Kızgın | öfke: "tepem attı" öfke |
| ✓ | Havalara uçtum, sınavı kazandım! | Mutlu | Mutlu | sevinç: "havalara uçtum" sevinç; "kazandım" sevinç |
| ✓ | İçim burkuldu, çok kötü oldum. | Üzgün | Üzgün | üzüntü: "içim burkuldu" üzüntü; "kötü" olumsuz (pekiştirilmiş) |
| ✓ | Oh be, sonunda rahatladım. | Sakin | Sakin | sakinlik: "oh be" sakinlik; "rahatladım" sakinlik |
| ✓ | Canım çok sıkkın bugün. | Üzgün | Üzgün | üzüntü: "canım çok sıkkın" üzüntü |
| ✓ | Ödüm koptu, kapı birden açıldı. | olumsuz | Üzgün | üzüntü, özellikle korku: "ödüm koptu" korku |
| ✓ | Mutlu musun? | duygu yok | duygu yok | duygu ipucu yok (sadece soru) |
| ✓ | Neden hep benim başıma geliyor bu? | olumsuz | Kızgın | öfke: "neden hep" öfke; "başıma geliyor" olumsuz |
| ✓ | Harika ya, yine otobüsü kaçırdım. | Kızgın | Kızgın | öfke: "harika" sevinç → öfke (ironi olabilir); "kaçırdım" olumsuz olay |
| ✓ | Ne güzel, gene her şey bozuldu. | Kızgın | Kızgın | öfke: "güzel" sevinç → öfke (ironi olabilir); "bozuldu" olumsuz olay |
| ✓ | Yemek güzeldi ama servis berbattı. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "güzeldi" sevinç; "berbattı" olumsuz ("ama"dan sonra) |
| ✓ | Biraz yorgunum ama mutluyum. | Mutlu | Mutlu | sevinç: "yorgunum" üzüntü (hafifletilmiş); "mutluyum" sevinç ("ama"dan sonra) |
| ✓ | Çok teşekkür ederim, eline sağlık. | Mutlu | Mutlu | sevinç: "teşekkür" sevinç (pekiştirilmiş); "eline sağlık" sevinç |
| ✓ | Defol git buradan! | Kızgın | Kızgın | öfke: "defol" öfke |
| ✓ | Kafayı yiyeceğim, hâlâ çalışmıyor! | Kızgın | Kızgın | öfke: "kafayı yiyeceğim" öfke |
| ✓ | Babamı kaybettik, çok zor günler geçiriyoruz. | Üzgün | Üzgün | üzüntü: "kaybettik" üzüntü; "zor günler" üzüntü (pekiştirilmiş) |
| ✓ | Tatildeyiz, deniz kenarında kafa dinliyoruz. | Sakin | Sakin | sakinlik: "kafa dinliyoruz" sakinlik |
| ✓ | Bebeğimiz doğdu, dünyalar bizim oldu! | Mutlu | Mutlu | sevinç: "dünyalar bizim oldu" sevinç |
| ✓ | Bu ne rezalet, bir daha asla gelmem! | Kızgın | Kızgın | öfke: "rezalet" öfke; "bir daha asla" öfke |
| ✓ | Kimse aramadı, yapayalnızım. | Üzgün | Üzgün | üzüntü: "kimse aramadı" üzüntü; "yapayalnızım" üzüntü |
| ✓ | Sorun yok, hallederiz. | Sakin | Sakin | sakinlik: "sorun yok" sakinlik; "hallederiz" sakinlik |
| ✓ | Hiç fena değil aslında. | olumlu | olumlu | olumlu (mutlu ya da sakin): "fena" olumsuz yok (olumsuzluk) |
| ✓ | Kötü değil. | olumlu | olumlu | olumlu (mutlu ya da sakin): "kötü" olumsuz yok (olumsuzluk) |
| ✓ | Hiç sinirlenmedim, gayet sakinim. | Sakin | Sakin | sakinlik: "sinirlenmedim" öfke yok (olumsuzluk); "sakinim" sakinlik (pekiştirilmiş) |
| ✓ | Üzülme, her şey düzelecek. | olumlu | Sakin | sakinlik: "üzülme" üzüntü yok (olumsuzluk); "düzelecek" sakinlik |
| ✓ | Çok çok mutluyum 😊 | Mutlu | Mutlu | sevinç: "mutluyum" sevinç (pekiştirilmiş); emoji → sevinç |
| ✓ | 😡😡 | Kızgın | Kızgın | öfke: emoji → öfke |
| ✓ | Yine mi geç kaldın?! | Kızgın | Kızgın | öfke: "yine mi" öfke; "geç kaldın" olumsuz olay |
| ✓ | Saat kaç? | duygu yok | duygu yok | duygu ipucu yok |
| ✓ | Kardeşim hastanede, çok endişeliyim. | olumsuz | Üzgün | üzüntü, özellikle korku: "endişeliyim" korku (pekiştirilmiş) |
| ✓ | Ağzım kulaklarımda, maaşa zam geldi. | Mutlu | Mutlu | sevinç: "ağzım kulaklarımda" sevinç |
| ✓ | Sana güveniyordum, kalbimi kırdın. | Üzgün | Üzgün | üzüntü: "kalbimi kırdın" üzüntü |
| ✓ | Off ya, yeter artık! | Kızgın | Kızgın | öfke: "off" öfke; "yeter" öfke |
| ✓ | Tüh, treni kaçırdık. | olumsuz | Üzgün | üzüntü: "tüh" üzüntü; "kaçırdık" olumsuz olay |
| ✓ | Yaşasın, kar yağıyor! | Mutlu | Mutlu | sevinç: "yaşasın" sevinç |
| ✓ | İçim rahat, elimden geleni yaptım. | Sakin | Sakin | sakinlik: "içim rahat" sakinlik |
| ✓ | Allah kahretsin, araba yine bozuldu. | Kızgın | Kızgın | öfke: "kahretsin" öfke; "bozuldu" olumsuz olay |
| ✓ | Midem bulandı, çok iğrenç. | olumsuz | Kızgın | öfke, özellikle iğrenme: "midem bulandı" iğrenme; "iğrenç" iğrenme (pekiştirilmiş) |
| ✓ | Seni seviyorum. | Mutlu | Mutlu | sevinç, özellikle sevgi: "seviyorum" sevgi |
| ✓ | Artık seni sevmiyorum. | olumsuz | olumsuz | olumsuz (kızgın ya da üzgün): "sevmiyorum" sevgi → olumsuz (olumsuzluk) |
| ✓ | Huzursuzum, bir şeyler ters gidiyor. | olumsuz | Üzgün | üzüntü, özellikle korku: "huzursuzum" korku |
| ✓ | Keyfim yerinde, her şey güzel. | olumlu | Mutlu | sevinç: "keyfim yerinde" sevinç; "güzel" sevinç |
| ✓ | Toplantı ertelendi, yarın konuşuruz. | duygu yok | duygu yok | duygu ipucu yok |
| ✓ | Rezil oldum, herkesin önünde. | olumsuz | Üzgün | üzüntü: "rezil oldum" üzüntü |
| ✓ | Tebrikler, harika iş çıkardın! | Mutlu | Mutlu | sevinç: "tebrikler" sevinç; "harika" sevinç |
| ✓ | Dayanamıyorum artık, hep aynı şey! | Kızgın | Kızgın | öfke: "dayanamıyorum" öfke; "hep aynı" öfke |
| ✓ | Mutluluktan ağladım. | Mutlu | Mutlu | sevinç: "mutluluktan" sevinç; "ağladım" üzüntü ("mutluluktan" yüzünden) |
| ✓ | Kızmıyorum ama çok kırıldım. | Üzgün | Üzgün | üzüntü: "kızmıyorum" öfke yok (olumsuzluk); "kırıldım" üzüntü (pekiştirilmiş, "ama"dan sonra) |

Türe göre:

| Tür | Doğru |
|---|---|
| deyim | 13/13 |
| duygusuz | 2/2 |
| düz | 16/16 |
| ek | 1/1 |
| emoji | 2/2 |
| ironi | 2/2 |
| karışık | 4/4 |
| olumsuzluk | 8/8 |
| soru | 4/4 |
| ünlem | 4/4 |
