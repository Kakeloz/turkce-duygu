"""Ay Sonu projelerindeki replikleri (ses aralığı + metin + oyunculuk notu) tek listeye toplar. Çıktı: ay_sonu/veri/replikler.json"""
import ast, difflib, glob, json, os, re, runpy, sys, wave
_Y = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yerel.txt")   # proje klasörünün yolu (depoya girmez)
KOK = os.environ.get("AY_SONU_KOK") or (open(_Y, encoding="utf8").read().strip() if os.path.exists(_Y) else "projects")
CIKTI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri")
def norm(x):
    x = re.sub(r"[^\wçğıöşüâîû]", "", x.replace("İ", "i").replace("I", "ı").lower())
    return x.translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
def satirlar(d):
    """Bir proje klasörünün replikleri: zaman aralığı + metin + not."""
    ad = os.path.basename(d); g = runpy.run_path(d + "/script_data.py"); L = g["LINES"]; V = g.get("VOICES", {}); S = g.get("STYLE", {}); C = g.get("CFG", {})
    ww = json.load(open(d + "/artifacts/whisper_t.json", encoding="utf8"))["words"]; w = wave.open(d + "/assets/audio/narration_t.wav"); sure = w.getnframes() / w.getframerate(); w.close()
    k, lo, sat, t = [], [], [], {}
    for i, l in enumerate(L):
        for x in re.findall(r"\S+", l["text"]): k.append(norm(x)); lo.append(i)
    for a, b, n in difflib.SequenceMatcher(None, k, [norm(x[2]) for x in ww], autojunk=False).get_matching_blocks():
        for j in range(n): t.setdefault(lo[a + j], []).append((ww[b + j][0], ww[b + j][1]))
    for i, l in enumerate(L):
        n = lo.count(i)
        if i not in t or len(t[i]) < max(1, 0.5 * n): continue
        a, b = min(x[0] for x in t[i]), max(x[1] for x in t[i]); s = l["spk"]; st = l.get("style", ""); baz = S.get(s, "") if isinstance(S, dict) else ""
        sat.append(dict(proje=ad, id=l["id"], spk=s, ses=(V.get(s) or ["", "?"])[1], metin=l["text"], baz=baz, not_=st.replace(baz, "").strip() if baz else st, bas=round(a, 3), bit=round(b, 3), kelime=n, sure=sure, tempo=C.get("tempo", 1.08), sahne=l["scene"], sira=i / len(L)))
    return sat
def ana():
    os.makedirs(CIKTI, exist_ok=True); sat, atla = [], {}
    for sd in sorted(glob.glob(KOK + "/*/script_data.py")):
        d = os.path.dirname(sd).replace("\\", "/"); ad = os.path.basename(d)
        if ad.startswith("_") or not all(os.path.exists(d + x) for x in ("/artifacts/whisper_t.json", "/assets/audio/narration_t.wav")): atla[ad] = "ses/zaman yok"; continue
        try: sat += satirlar(d)
        except Exception as e: atla[ad] = repr(e)[:90]
    json.dump(sat, open(CIKTI + "/replikler.json", "w", encoding="utf8"), ensure_ascii=False, indent=0)
    print(len(sat), "replik,", len({x["proje"] for x in sat}), "proje; atlanan:", atla)
if __name__ == "__main__": ana()
