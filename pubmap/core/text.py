"""Accents in the exported site: one Unicode form, and repair of UTF-8 text that was read as Latin-1."""
import re
import unicodedata

# "é" read with the wrong encoding shows as "Ã©", "’" as "â€™": a lead byte followed by a continuation byte
_BROKEN = re.compile("[Â-Åâ][\u0080-¿ŒœŠšŸŽžƒˆ˜"
                     "–—‘-‚“-„†-•…‰‹›€™]")
LOST = "�"  # the character shown when the original letter is gone


def _bytes(text):
    out = bytearray()
    for ch in text:
        out += bytes([ord(ch)]) if ord(ch) < 256 else ch.encode("cp1252")
    return bytes(out)


def clean(text):
    """Composed accents (NFC: "e" + accent becomes "é") and wrongly decoded UTF-8 put right."""
    if text.isascii():
        return text
    if _BROKEN.search(text):
        try:
            text = _bytes(text).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass  # not a wrong decoding: leave the text as it is
    return unicodedata.normalize("NFC", text)


def clean_tree(value):
    """Same, for every string (keys included) of a JSON-like structure."""
    if isinstance(value, str):
        return clean(value)
    if isinstance(value, dict):
        return {clean(k) if isinstance(k, str) else k: clean_tree(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean_tree(v) for v in value]
    return value


def to_ascii(text):
    """Plain letters for file names: "Cœur d'Île" gives "Coeur d'Ile"."""
    for a, b in (("œ", "oe"), ("Œ", "OE"), ("æ", "ae"), ("Æ", "AE"), ("ß", "ss"), ("ø", "o"), ("Ø", "O"), ("ł", "l"), ("Ł", "L")):
        text = text.replace(a, b)
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
