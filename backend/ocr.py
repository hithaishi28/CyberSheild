"""Safe image OCR preprocessing. Tesseract executable must be installed separately."""
import os
from pathlib import Path
import shutil


def tesseract_executable():
    """Return the resolved path to tesseract executable if present on PATH or standard install locations."""
    found = shutil.which("tesseract")
    if found:
        return found
    candidates = [
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def extract_text(path):
    """Preprocess an uploaded screenshot and extract text via Tesseract OCR."""
    try:
        import cv2
        from PIL import Image
        import pytesseract
    except ImportError as exc:
        raise RuntimeError(
            "Screenshot OCR dependencies are missing. Run `python -m pip install -r requirements.txt` in the backend folder."
        ) from exc

    exe = tesseract_executable()
    if exe:
        pytesseract.pytesseract.tesseract_cmd = exe

    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("That image could not be opened. Try a PNG or JPEG screenshot.")
    h, w = image.shape[:2]
    if max(h, w) > 5000:
        raise ValueError("Image is too large for local OCR (maximum dimension 5000px).")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    # Keep OCR responsive on the free hosting tier.  Enlarging an already
    # high-resolution screenshot adds little accuracy but can make the three
    # language OCR pass exceed the browser request timeout.
    longest_side = max(h, w)
    # Screenshot text is already rasterised.  Avoid enlarging it, and limit
    # very large uploads before invoking the comparatively expensive
    # multilingual OCR engine.
    scale = min(1.0, 900 / longest_side)
    if scale != 1.0:
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    pil_image = Image.fromarray(gray)

    # A project-local language bundle avoids changing the machine-wide Tesseract install.
    language_dir = Path(__file__).resolve().parent / "tessdata"
    config = "--psm 6"
    if all((language_dir / f"{lang}.traineddata").is_file() for lang in ("eng", "hin", "kan")):
        config += f' --tessdata-dir "{language_dir}"'

    try:
        # Do not request a language pack that isn't present in the running
        # container.  This is especially important on hosting platforms where
        # only a subset of the optional Tesseract language packages may exist.
        available_languages = set(pytesseract.get_languages(config=config))
        languages = [lang for lang in ("eng", "hin", "kan") if lang in available_languages]
        if "eng" not in languages:
            raise ValueError(
                "Tesseract is installed, but its English language data is unavailable. "
                "Install the tesseract-ocr-eng package and restart the server."
            )
        # Start with a compact English pass.  It is much faster on a free
        # hosting CPU and reliably captures Latin-script URLs, OTPs, bank
        # names and KYC terms.  Only use the heavier multilingual engine when
        # that first pass finds virtually no text.
        fast_text = pytesseract.image_to_string(
            pil_image, config=f"{config} --oem 1", lang="eng", timeout=18
        ).strip()
        if len(fast_text) >= 4 or languages == ["eng"]:
            return fast_text
        return pytesseract.image_to_string(
            pil_image, config=f"{config} --oem 1", lang="+".join(languages), timeout=28
        ).strip()
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract OCR is not installed or not on PATH. Install it and the eng, hin and kan language packs, then restart the server."
        ) from exc
    except ValueError:
        raise
    except RuntimeError as exc:
        if "timeout" in str(exc).lower():
            raise RuntimeError(
                "OCR took too long for this image. Crop the message area or upload a clearer screenshot and retry."
            ) from exc
        raise RuntimeError(
            "OCR could not finish for this image. Try a clearer screenshot with larger text, then retry."
        ) from exc
    except Exception as exc:
        raise RuntimeError(
            "OCR could not finish for this image. Try a clearer screenshot with larger text, then retry."
        ) from exc
