"""Kurulum kontrolü: hangi parçalar hazır, hangileri eksik, eksikse ne yapılmalı.

`turkce-duygu kontrol` komutu bunu çalıştırır. Kod bilmeyen kullanıcı "neden çalışmıyor"
sorusunun cevabını tek ekranda görür.
"""

from __future__ import annotations

import importlib.util
import platform
import sys


def _var(paket: str) -> bool:
    try:
        return importlib.util.find_spec(paket) is not None
    except (ImportError, ValueError):
        return False


PARCALAR = [
    # (paket, ad, zorunlu mu, eksikse ne yapılmalı)
    ("numpy", "Temel hesaplama", True, "pip install numpy"),
    ("librosa", "Ses ölçümleri", True, "pip install librosa"),
    ("soundfile", "WAV okuma", True, "pip install soundfile"),
    ("torch", "Yapay zekâ altyapısı (PyTorch)", True, "pip install torch"),
    ("transformers", "Hazır modeller", True, "pip install transformers"),
    ("faster_whisper", "Yazıya dökme (Whisper)", True, "pip install faster-whisper"),
    ("gradio", "Tarayıcı arayüzü", False, "pip install gradio"),
    ("demucs", "Arka plan müziğini ayırma", False, 'pip install "turkce-duygu[ayirma]"'),
    ("pyannote.audio", "Konuşmacı ayırma", False, 'pip install "turkce-duygu[konusmaci]"'),
]


def _internet(adres: str, sure: float = 5.0) -> bool:
    import urllib.request

    try:
        urllib.request.urlopen(urllib.request.Request(adres, method="HEAD"), timeout=sure)  # noqa: S310
        return True
    except Exception as hata:  # noqa: BLE001
        # 4xx yanıtı da sunucuya ulaşıldığını gösterir
        return getattr(hata, "code", None) is not None and hata.code < 500


def kontrol_et(internet: bool = True) -> dict:
    from .ses import ffmpeg_bul

    sonuc = {"python": platform.python_version(), "python_uygun": sys.version_info >= (3, 9),
             "parcalar": [], "ffmpeg": ffmpeg_bul(), "gpu": None, "internet": None}
    for paket, ad, zorunlu, cozum in PARCALAR:
        sonuc["parcalar"].append({"paket": paket, "ad": ad, "zorunlu": zorunlu, "var": _var(paket), "cozum": cozum})
    if _var("torch"):
        try:
            import torch

            sonuc["gpu"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else ""
        except Exception:  # noqa: BLE001
            sonuc["gpu"] = ""
    if internet:
        sonuc["internet"] = {"Hugging Face (model indirme)": _internet("https://huggingface.co"),
                             "PyPI (paket kurma)": _internet("https://pypi.org/simple/")}
    return sonuc


def kontrol_yaz(s: dict) -> str:
    satir = [f"Python {s['python']}: " + ("uygun" if s["python_uygun"] else "ESKİ, en az 3.9 gerekli")]
    eksik_zorunlu = []
    for p in s["parcalar"]:
        isaret = "✓" if p["var"] else ("✗" if p["zorunlu"] else "-")
        ek = "" if p["var"] else f"  → {p['cozum']}" + ("" if p["zorunlu"] else "  (isteğe bağlı)")
        satir.append(f"{isaret} {p['ad']}{ek}")
        if p["zorunlu"] and not p["var"]:
            eksik_zorunlu.append(p)
    satir.append(("✓ ffmpeg (mp3, m4a, video okuma): " + s["ffmpeg"]) if s["ffmpeg"] else
                 "✗ ffmpeg yok: sadece wav/flac/ogg okunur  → pip install imageio-ffmpeg")
    if s["gpu"] is not None:
        satir.append(f"✓ Ekran kartı: {s['gpu']}" if s["gpu"] else
                     "- Ekran kartı (GPU) yok: işlem işlemcide yapılır, uzun kayıtlarda yavaş olabilir")
    if s["internet"]:
        for ad, var in s["internet"].items():
            satir.append(f"{'✓' if var else '✗'} İnternet: {ad}" + (
                "" if var else "  → ilk kullanımda modeller indirilemez; analiz sadece ses tonuyla yapılır"))
    satir.append("")
    if eksik_zorunlu:
        satir.append("Eksik zorunlu parçalar var. En kolayı: pip install -e .   (proje klasöründe)")
    else:
        satir.append("Temel kurulum tamam. Deneme: turkce-duygu metin \"Bugün çok mutluyum\"")
    return "\n".join(satir)
