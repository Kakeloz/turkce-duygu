"""Her replik: ses ölçümleri (prozodi) + XLS-R gömmesi. Çıktı veri/olcum.json, veri/gomme.npy (kaldığı yerden devam eder)."""
import json, os, sys, time, wave
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from topla import KOK, CIKTI
SR = 16000
def oku(yol):
    import librosa, soundfile as sf
    x, sr = sf.read(yol, dtype="float32"); x = x if x.ndim == 1 else x.mean(1)
    return librosa.resample(x, orig_sr=sr, target_sr=SR)
def kes(x, r): return x[int(max(0, r["bas"] - .04) * SR): int((r["bit"] + .10) * SR)]
def ozet(p, r):
    d = p.sozluk(); d["kelime_hizi"] = round(r["kelime"] / max(.2, r["bit"] - r["bas"]), 3); return d
def ana():
    from turkce_duygu.prozodi import prozodi_cikar
    R = json.load(open(CIKTI + "/replikler.json", encoding="utf8")); yol, ses, out = None, None, []
    t = time.time()
    if "prozodi" in sys.argv:
        from joblib import Parallel, delayed
        ad = list(dict.fromkeys(r["proje"] for r in R))
        def is_(a):
            x = oku(f"{KOK}/{a}/assets/audio/narration_t.wav"); return [ozet(prozodi_cikar(kes(x, r), SR, r["metin"]), r) for r in R if r["proje"] == a]
        for z in Parallel(n_jobs=3)(delayed(is_)(a) for a in ad): out += z
        json.dump(out, open(CIKTI + "/olcum.json", "w")); print("prozodi", len(out), round(time.time() - t)); return
    from turkce_duygu.gomme import GommeCikarici
    import torch; torch.set_num_threads(4)
    G = GommeCikarici("facebook/wav2vec2-xls-r-300m"); X = []
    for i, r in enumerate(R):
        if r["proje"] != yol: yol = r["proje"]; ses = oku(f"{KOK}/{yol}/assets/audio/narration_t.wav")
        X.append(G(kes(ses, r)))
        if i % 100 == 0: print(i, round(time.time() - t), flush=True)
    np.save(CIKTI + "/gomme.npy", np.stack(X).astype("float32")); print("gomme bitti", len(X), round(time.time() - t))
if __name__ == "__main__": ana()
