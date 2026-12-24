"""Ses dosyası okuma yardımcıları.

Her ses ve video biçimi okunur (wav, mp3, m4a, ogg, opus, flac, aac, mp4, mkv, webm, mov...).
WAV/FLAC/OGG doğrudan okunur; diğerleri için ffmpeg kullanılır. ffmpeg bilgisayarda yoksa
pip ile gelen `imageio-ffmpeg` paketinin içindeki ffmpeg denenir.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np

from .sabitler import ORNEKLEME_HIZI

SES_UZANTILARI = {".wav", ".mp3", ".m4a", ".ogg", ".oga", ".opus", ".flac", ".aac", ".wma", ".aif", ".aiff",
                  ".amr", ".3gp"}
VIDEO_UZANTILARI = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".mpg", ".mpeg", ".wmv", ".flv", ".ts"}
DESTEKLENEN_UZANTILAR = SES_UZANTILARI | VIDEO_UZANTILARI


class SesOkumaHatasi(RuntimeError):
    """Dosya okunamadığında kullanıcıya anlaşılır Türkçe mesajla verilir."""


def ffmpeg_bul() -> str | None:
    """Sistemdeki ffmpeg'i, yoksa imageio-ffmpeg paketindekini döner; ikisi de yoksa None."""
    yol = shutil.which("ffmpeg")
    if yol:
        return yol
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 - paket yok ya da içinde ffmpeg yok
        return None


def _ffmpeg_ile_oku(yol: Path, sr: int, baslangic: float | None = None, sure: float | None = None) -> np.ndarray:
    ffmpeg = ffmpeg_bul()
    if not ffmpeg:
        raise SesOkumaHatasi(
            f"\"{yol.name}\" okunamadı: bu biçim için ffmpeg gerekli ama bulunamadı. "
            "Çözüm: pip install imageio-ffmpeg  (ya da Windows'ta: winget install ffmpeg, "
            "Mac'te: brew install ffmpeg, Linux'ta: sudo apt install ffmpeg)")
    komut = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    if baslangic is not None:
        komut += ["-ss", f"{baslangic:.3f}"]
    komut += ["-i", str(yol)]
    if sure is not None:
        komut += ["-t", f"{sure:.3f}"]
    komut += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    try:
        cikti = subprocess.run(komut, capture_output=True, check=False)
    except OSError as e:  # pragma: no cover
        raise SesOkumaHatasi(f"ffmpeg çalıştırılamadı: {e}") from e
    if cikti.returncode != 0:
        hata = cikti.stderr.decode("utf-8", "replace").strip().splitlines()
        neden = hata[-1] if hata else "bilinmeyen hata"
        if "does not contain any stream" in neden or "Output file #0 does not contain" in neden:
            neden = "dosyada ses yok"
        raise SesOkumaHatasi(f"\"{yol.name}\" okunamadı ({neden}). Dosya bozuk ya da ses içermiyor olabilir.")
    ses = np.frombuffer(cikti.stdout, dtype=np.float32)
    if ses.size == 0:
        raise SesOkumaHatasi(f"\"{yol.name}\" içinde ses bulunamadı.")
    return ses.copy()


def ses_yukle(yol: str | Path, sr: int = ORNEKLEME_HIZI) -> np.ndarray:
    """Herhangi bir ses ya da video dosyasını 16 kHz mono float32 olarak okur."""
    yol = Path(yol)
    if not yol.exists():
        raise FileNotFoundError(f"Dosya bulunamadı: {yol}")
    if yol.is_dir():
        raise SesOkumaHatasi(f"\"{yol}\" bir klasör. Klasördeki tüm kayıtlar için: turkce-duygu toplu \"{yol}\"")
    if yol.stat().st_size == 0:
        raise SesOkumaHatasi(f"\"{yol.name}\" boş bir dosya.")

    if yol.suffix.lower() in (".wav", ".flac", ".ogg", ".oga", ".aif", ".aiff"):
        try:
            import soundfile as sf

            veri, kaynak_sr = sf.read(str(yol), dtype="float32", always_2d=True)
            ses = veri.mean(axis=1)
            if kaynak_sr != sr:
                import librosa

                ses = librosa.resample(ses, orig_sr=kaynak_sr, target_sr=sr)
            return np.ascontiguousarray(ses, dtype=np.float32)
        except Exception:  # noqa: BLE001 - soundfile okuyamazsa ffmpeg denensin
            pass
    try:
        return _ffmpeg_ile_oku(yol, sr)
    except SesOkumaHatasi:
        # Son çare: librosa'nın kendi okuyucuları
        try:
            import librosa

            ses, _ = librosa.load(str(yol), sr=sr, mono=True)
            if ses.size:
                return ses.astype(np.float32)
        except Exception:  # noqa: BLE001
            pass
        raise


def aralik_yukle(yol: str | Path, baslangic: float, bitis: float, sr: int = ORNEKLEME_HIZI) -> np.ndarray:
    """Uzun bir kaydın (ör. dizi bölümü) sadece istenen aralığını okur; tamamını belleğe almaz."""
    yol = Path(yol)
    if not yol.exists():
        raise FileNotFoundError(f"Dosya bulunamadı: {yol}")
    return _ffmpeg_ile_oku(yol, sr, baslangic, bitis - baslangic)


def kes(ses: np.ndarray, baslangic: float, bitis: float, sr: int = ORNEKLEME_HIZI) -> np.ndarray:
    """Saniye cinsinden [baslangic, bitis] aralığını keser."""
    a = max(0, int(baslangic * sr))
    b = min(len(ses), int(bitis * sr))
    return ses[a:b]


def sabit_pencereler(sure: float, pencere: float = 4.0, kayma: float | None = None):
    """Metin çıkarılmadan analiz için sesi eşit parçalara böler. (başlangıç, bitiş) listesi döner."""
    kayma = kayma or pencere
    parcalar = []
    t = 0.0
    while t < sure:
        parcalar.append((round(t, 2), round(min(t + pencere, sure), 2)))
        t += kayma
    # Çok kısa son parçayı bir öncekiyle birleştir.
    if len(parcalar) > 1 and parcalar[-1][1] - parcalar[-1][0] < 1.0:
        son = parcalar.pop()
        parcalar[-1] = (parcalar[-1][0], son[1])
    return parcalar
