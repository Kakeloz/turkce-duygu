"""Seslendirme ajanına ölçüme dayalı direktif. Kullanım: direktif.py <proje> [<proje> ...]   (prep sonrası; render ÖNCESİ)
Çıktı: projects/<proje>/artifacts/ses_direktif.md + .json. Yalnız güvenilir ölçülen dört şey: tempo, ses kontrastı, fısıltı, bağırma.
Kuru/sıcak/kırgın/heyecanlı gibi tonlar bu veriyle ayırt EDİLEMİYOR; direktif bunlar hakkında susar, karar kulakta kalır."""
import json, os, sys, warnings; warnings.filterwarnings("ignore")
import joblib, numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from topla import KOK, satirlar; from olc import SR, kes, oku, ozet; from egit import goreli, olcu_matrisi; from ton import ton
# Tempo narration_t üstünden ölçülür (repliklerin arasına boşluk EKLENMEDEN önce); 8 hit: 2,00-2,16. Boşluklu narration_p'de aynı hitler 1,76-1,97: ikisini karıştırma.
HEDEF = (2.0, 2.2); KONTRAST = 2.0      # 8 hitte anlatıcı replikleri arası şiddet farkı en az 1,99 dB; hit ile zayıfı AYIRMIYOR, yalnız "alışılmışın dışında" işareti
def olc(ad, G=None):
    from turkce_duygu.prozodi import prozodi_cikar
    d = f"{KOK}/{ad}"; R = satirlar(d); x = oku(d + "/assets/audio/narration_t.wav")
    P = [ozet(prozodi_cikar(kes(x, r), SR, r["metin"]), r) for r in R]
    return d, R, P, np.stack([G(kes(x, r)) for r in R]) if G else None
def calis(ad, U, G):
    d, R, P, X = olc(ad, G); g = [(r["proje"], r["ses"]) for r in R]; xo = olcu_matrisi(P); xr, _ = goreli(xo, g, U["ref"]); xg, _ = goreli(X, g, U["gref"])
    sure = R[0]["sure"]
    import runpy; S = runpy.run_path(d + "/script_data.py"); n = sum(len(l["text"].split()) for l in S["LINES"]); hiz = n / sure; ayar, rep = [], []
    ex = S["CFG"].get("extra", {}); tempo = S["CFG"].get("tempo", 1.08)
    if hiz < HEDEF[0]:
        ayar.append(f"TEMPO DÜŞÜK: {hiz:.2f} kelime/sn (boşluksuz), hedef 2,0-2,2; yaklaşık {sure - n / HEDEF[0]:.1f} sn fazla. En yavaş repliklerde '…' yerine virgül koyup yalnız o repliği yeniden üret. tempo {tempo}: 1,08'i GEÇME.")
    elif hiz > HEDEF[1]: ayar.append(f"TEMPO YÜKSEK: {hiz:.2f} kelime/sn (boşluksuz), hedef 2,0-2,2. tempo değerini düşür (şu an {tempo}).")
    f = np.array([r["ses"] == "Fenrir" for r in R]); kon = float(np.nanstd(xo[f, 0])) if f.sum() >= 4 else None
    if kon is not None and kon < KONTRAST:
        a = [R[k]["id"] for k in np.where(f)[0][np.argsort(np.abs(xr[f, 0]))[:3]]]
        ayar.append(f"KULAKLA BAK, anlatıcı düz olabilir: Fenrir replikleri arasındaki ses farkı {kon:.1f} dB (hitlerde en az 2,0, ortanca 2,6). En ortalama kalan replikler: {', '.join(a)}. Dinleyince gerçekten düzse birinin notuna 'fısıltıya yakın', birine 'haber verir gibi yüksek' ekle; düz değilse dokunma (bu ölçü hit ile zayıf videoyu ayırmıyor).")
    for k, r in enumerate(R):
        a, b = ton(r["not_"])
        for t in U["model"]:
            if t != a: continue
            puan = float(U["model"][t].predict_proba(xg[k:k + 1])[0, 1]); e = U["esik"][t]; dB, st = float(xr[k, 0]), float(xr[k, 2])
            zayif = puan < e["puan"] and (dB > e["siddet"] if t == "fisilti" else (dB < e["siddet"] + .5 and st < e["perde"] + 1))
            if zayif:
                o = [q for q in U["ornek"][t] if q["ses"] == r["ses"]][:2] or U["ornek"][t][:2]
                rep.append(dict(id=r["id"], metin=r["metin"], istenen=t, siddet_db=round(dB, 1), perde_yarim_ton=round(st, 1), model=round(puan, 2), ornek_notlar=[q["not_"] for q in o]))
    J = dict(proje=ad, kelime_sn=round(hiz, 2), kontrast_db=round(kon, 2) if kon is not None else None, ayar=ayar, replik=rep)
    TA = dict(fisilti="fısıltı", bagirma="bağırma")
    m = [f"# Ses direktifi: {ad}", "", f"Ölçüm: {hiz:.2f} kelime/sn (boşluksuz)" + (f" · anlatıcı kontrastı {kon:.1f} dB" if kon is not None else ""), "", "## Ayarlar"] + ([f"- {s}" for s in ayar] or ["- Değişiklik gerekmiyor."]) + ["", "## Yeniden üretilecek replikler"]
    for q in rep: m += [f"- **{q['id']}** \"{q['metin']}\": notta {TA[q['istenen']]} isteniyor ama duyulmuyor (kendi ortalamasına göre {q['siddet_db']:+.1f} dB, {q['perde_yarim_ton']:+.1f} yarım ton). Bizde işe yarayan not kalıpları: " + " | ".join(f"\"{o}\"" for o in q["ornek_notlar"])]
    if not rep: m += ["- Yok."]
    m += ["", "## Ajana kural", "- En çok BİR tur düzelt, sonra dur ve sesi kullanıcıya dinlet; ölçüm kulağın yerini tutmaz.", "- Senaryo sözünü ve STYLE bazını değiştirme; yalnız replik notu, CFG ve noktalama.", "- Kuru, sıcak, kırgın, heyecanlı tonlar ölçülmedi: 'sorun yok' demek değildir."]
    open(d + "/artifacts/ses_direktif.md", "w", encoding="utf8").write("\n".join(m) + "\n"); json.dump(J, open(d + "/artifacts/ses_direktif.json", "w", encoding="utf8"), ensure_ascii=False, indent=1); print("\n".join(m), "\n", flush=True)
if __name__ == "__main__":
    import torch; torch.set_num_threads(4)
    from turkce_duygu.gomme import GommeCikarici
    Y = D + "/modeller/uzman.joblib"; U = joblib.load(Y if os.path.exists(Y) else D + "/yayin/uzman.joblib"); G = GommeCikarici("facebook/wav2vec2-xls-r-300m")
    for ad in sys.argv[1:]: calis(ad, U, G)
