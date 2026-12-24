"""Yalnız güvenilir duyulan iki ton için model: fısıltı ve bağırma (AUC ~0.7-0.75, proje dışı test). Eşikler ve örnek notlar da burada saklanır."""
import json, os, sys, warnings; warnings.filterwarnings("ignore")
import joblib, numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from ton import ton, temizle; from topla import CIKTI; from egit import goreli, olcu_matrisi, yap
from sklearn.model_selection import GroupKFold
IKI = ("fisilti", "bagirma")
def ana():
    R = json.load(open(CIKTI + "/replikler.json", encoding="utf8")); P = json.load(open(CIKTI + "/olcum.json")); G = np.load(CIKTI + "/gomme.npy")
    g = [(r["proje"], r["ses"]) for r in R]; xr, ref = goreli(olcu_matrisi(P), g); xg, gref = goreli(G, g)
    E = [ton(r["not_"])[0] for r in R]; i = np.array([k for k, e in enumerate(E) if e]); pr = np.array([R[k]["proje"].split("-v")[0].replace(" (yayınlandı)", "") for k in i])
    paket = {"ref": ref, "gref": gref, "model": {}, "esik": {}, "ornek": {}}
    for t in IKI:
        y = np.array([E[k] == t for k in i]).astype(int); q = np.zeros(len(i))
        for a, b in GroupKFold(8).split(i, y, pr): q[b] = yap(.003).fit(xg[i[a]], y[a]).predict_proba(xg[i[b]])[:, 1]
        k = i[y == 1]; qq = q[y == 1]
        paket["model"][t] = yap(.003).fit(xg[i], y)
        # "zayıf" = hem model puanı hem ölçü, tonu taşımayan repliklerin ortancasının altında
        paket["esik"][t] = dict(puan=float(np.median(q[y == 0])), siddet=float(np.median(xr[i[y == 0], 0])), perde=float(np.median(xr[i[y == 0], 2])))
        sira = np.argsort(-qq); paket["ornek"][t] = [dict(ses=R[k[s]]["ses"], metin=R[k[s]]["metin"], not_=temizle(R[k[s]]["not_"]), puan=round(float(qq[s]), 2)) for s in sira[: max(12, len(sira) // 2)]]
        print(t, paket["esik"][t], [(o["ses"], o["not_"][:60]) for o in paket["ornek"][t][:4]])
    os.makedirs(D + "/modeller", exist_ok=True); joblib.dump(paket, D + "/modeller/uzman.joblib")
if __name__ == "__main__": ana()
