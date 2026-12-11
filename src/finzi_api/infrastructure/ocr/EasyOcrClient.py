import logging
import threading
from dataclasses import dataclass
from functools import lru_cache

from finzi_api.core.errors import AppError, ServiceUnavailableError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OcrLine:
    text: str
    confidence: float
    # Four [x, y] corner points of the text box, clockwise from top-left
    bbox: list[list[float]]


class EasyOcrClient:
    """Thin wrapper around ``easyocr.Reader``. Loads the model weights once."""

    def __init__(self, languages: list[str]):
        try:
            import easyocr  # Linux only (see pyproject.toml), so import lazily
        except ImportError as exc:
            raise ServiceUnavailableError("OCR is not installed") from exc

        logger.info("Loading EasyOCR model for %s", languages)
        self._reader = easyocr.Reader(languages, gpu=False)
        # The reader is not documented as thread-safe, and FastAPI runs sync routes in threads
        self._lock = threading.Lock()

    def read_text(self, image: bytes) -> list[OcrLine]:
        try:
            with self._lock:
                results = self._reader.readtext(image)
        except Exception as exc:  # EasyOCR/OpenCV raise many error types
            raise AppError("Failed to read text from image") from exc

        return [
            OcrLine(
                text=text,
                confidence=float(confidence),
                bbox=[[float(x), float(y)] for x, y in bbox],
            )
            for bbox, text, confidence in results
        ]


@lru_cache
def get_easyocr_client() -> EasyOcrClient:
    return EasyOcrClient(["en"])
