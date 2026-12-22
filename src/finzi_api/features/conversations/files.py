import re

# The names a conversation file may have: letters, digits, dots, dashes, underscores and
# spaces, starting with a letter or digit, ending in .pdf. No slashes, so a name can never
# reach another folder in the bucket.
_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,95}\.pdf")
MAX_FILENAME_LENGTH = 100


def is_valid_filename(filename: str) -> bool:
    return (
        len(filename) <= MAX_FILENAME_LENGTH
        and ".." not in filename
        and _FILENAME.fullmatch(filename) is not None
    )


def normalize_filename(filename: str) -> str:
    """Turn a name the model chose into a valid one, ending in .pdf."""
    stem = re.sub(r"\.pdf$", "", filename.strip(), flags=re.IGNORECASE)
    stem = re.sub(r"[^A-Za-z0-9._ -]+", "-", stem)
    stem = re.sub(r"\.{2,}", ".", stem).lstrip(" ._-")[:95].rstrip(" ._-")
    return f"{stem or 'document'}.pdf"
