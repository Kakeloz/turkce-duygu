"""Ay Sonu ton modeli: ses -> istenen ton (8 sınıf). Ölçüm: hiçbir proje hem eğitimde hem testte değil.

Etiket, repliğe yazılan oyunculuk notundan gelir (istenen ton). Yani model "bu ses, bizde bu notla
üretilen seslere benziyor mu?" sorusunu yanıtlar; komik mi, izleyici ne hissetti bilmez.
"""
import json, os, sys
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from ton import TONLAR, ton
from topla import CIKTI

OLCU = ["siddet_db", "siddet_degiskenlik_db", "perde_hz", "perde_degiskenlik_st", "perde_aralik_st",
        "seslilik_orani", "hece_hizi", "duraklama_orani", "kelime_hizi", "sure_sn"]


def olcu_matrisi(P):
    x = np.array([[p.get(k) if p.get(k) is not None else np.nan for k in OLCU] for p in P], float)
    x[:, 2] = 12 * np.log2(x[:, 2] / 100)          # perde yarım tona çevrilir
    return x


def goreli(x, grup, ref=None):
    """Aynı projede aynı sesin ortancasına göre fark (en az 3 replik yoksa sesin genel ortancası)."""
    ses = np.array([g[1] for g in grup]); y = x.copy()
    genel = ref if ref is not None else {s: np.nanmedian(x[ses == s], 0) for s in set(ses)}
    for g in set(grup):
        sec = np.array([h == g for h in grup])
        orta = np.nanmedian(x[sec], 0) if sec.sum() >= 3 else genel.get(g[1], np.nanmedian(x, 0))
        y[sec] = x[sec] - orta
    return np.nan_to_num(y), genel


def yap(C):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000, class_weight="balanced"))


def birles(m, xp, xg):
    return (m["olcu"].predict_proba(xp) + m["gomme"].predict_proba(xg)) / 2


def ana():
    import joblib
    from sklearn.metrics import f1_score
    from sklearn.model_selection import GroupKFold
    R = json.load(open(CIKTI + "/replikler.json", encoding="utf8")); P = json.load(open(CIKTI + "/olcum.json")); G = np.load(CIKTI + "/gomme.npy")
    assert len(R) == len(P) == len(G)
    E = [ton(r["not_"]) for r in R]; grup = [(r["proje"], r["ses"]) for r in R]
    xo = olcu_matrisi(P); xr, ref = goreli(xo, grup); xg, gref = goreli(G, grup)
    var = np.array([e[0] is not None for e in E]); i = np.where(var)[0]
    y = np.array([TONLAR.index(E[k][0]) for k in i]); y2 = [E[k][1] for k in i]
    pr = np.array([R[k]["proje"].split("-v")[0].replace(" (yayınlandı)", "") for k in i]); ses = np.array([R[k]["ses"] for k in i])
    T = {k: np.zeros((len(i), len(TONLAR))) for k in ("cogunluk", "olcu", "gomme", "birlesik")}
    for a, b in GroupKFold(8).split(i, y, pr):
        for s in set(ses[b]):                       # taban: o sesin en sık tonu
            say = np.bincount(y[a][ses[a] == s], minlength=len(TONLAR)); T["cogunluk"][b[ses[b] == s]] = say + 1e-6
        m = {"olcu": yap(.3).fit(xr[i[a]], y[a]), "gomme": yap(.003).fit(xg[i[a]], y[a])}
        T["olcu"][b] = m["olcu"].predict_proba(xr[i[b]]); T["gomme"][b] = m["gomme"].predict_proba(xg[i[b]]); T["birlesik"][b] = birles(m, xr[i[b]], xg[i[b]])
    son = {}
    for k, t in T.items():
        sira = np.argsort(-t, 1); h = sira[:, 0]
        son[k] = dict(dogruluk=round(float((h == y).mean()), 3), ilk2=round(float((sira[:, :2] == y[:, None]).any(1).mean()), 3),
                      makro_f1=round(float(f1_score(y, h, average="macro", zero_division=0)), 3),
                      ses={s: round(float((h == y)[ses == s].mean()), 3) for s in ("Fenrir", "Kore")})
    h = T["birlesik"].argmax(1)
    son["ton_yakalama"] = {t: [round(float((h[y == n] == n).mean()), 2), int((y == n).sum())] for n, t in enumerate(TONLAR)}
    son["n"] = int(len(i)); son["proje"] = len(set(pr))
    os.makedirs(D + "/modeller", exist_ok=True)
    model = {"olcu": yap(.3).fit(xr[i], y), "gomme": yap(.003).fit(xg[i], y), "ref": ref, "gref": gref, "tonlar": TONLAR}
    joblib.dump(model, D + "/modeller/ton_modeli.joblib")
    oof = np.full((len(R), len(TONLAR)), np.nan); oof[i] = T["birlesik"]; np.save(CIKTI + "/oof.npy", oof)
    np.save(CIKTI + "/goreli.npy", xr)
    json.dump(son, open(CIKTI + "/olcum_sonucu.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print(json.dumps(son, ensure_ascii=False, indent=1))
    med = {t: dict(zip(OLCU, np.round(np.median(xr[i][y == n], 0), 2))) for n, t in enumerate(TONLAR)}
    for t, v in med.items(): print(t, {a: float(b) for a, b in v.items()})


if __name__ == "__main__":
    ana()
