"""Upload validation: file names, allowed types and content sniffing.

The server decides the MIME type from the (allow-listed) extension and checks
the file's first bytes match it. The browser-supplied Content-Type is ignored.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class FileType:
    ext: str
    mime: str
    label: str
    signatures: tuple[bytes, ...] = ()  # empty = text file (checked separately)


_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # legacy .doc/.xls/.ppt
_ZIP = b"PK\x03\x04"  # .docx/.xlsx/.pptx are zip containers

ALLOWED_TYPES: dict[str, FileType] = {
    t.ext: t
    for t in [
        FileType("pdf", "application/pdf", "PDF", (b"%PDF-",)),
        FileType("doc", "application/msword", "Word", (_OLE,)),
        FileType("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "Word", (_ZIP,)),
        FileType("ppt", "application/vnd.ms-powerpoint", "PowerPoint", (_OLE,)),
        FileType("pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation", "PowerPoint", (_ZIP,)),
        FileType("xls", "application/vnd.ms-excel", "Excel", (_OLE,)),
        FileType("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "Excel", (_ZIP,)),
        FileType("png", "image/png", "Image", (b"\x89PNG\r\n\x1a\n",)),
        FileType("jpg", "image/jpeg", "Image", (b"\xff\xd8\xff",)),
        FileType("jpeg", "image/jpeg", "Image", (b"\xff\xd8\xff",)),
        FileType("txt", "text/plain; charset=utf-8", "Text"),
        FileType("csv", "text/csv; charset=utf-8", "Text"),
    ]
}

SNIFF_BYTES = 8192
MAX_FILENAME_LENGTH = 200

# Windows reserved device names are rejected even with an extension.
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class FileValidationError(ValueError):
    """Message is safe to show to the uploader."""


def sanitize_filename(raw: str | None) -> tuple[str, str]:
    """Return (clean display name, lowercase extension) or raise.

    The display name is only ever shown to users and placed in
    Content-Disposition; it is never used to build a filesystem path.
    """
    if not raw:
        raise FileValidationError("The file has no name.")
    if "\x00" in raw:
        raise FileValidationError("The file name contains invalid characters.")
    # Reject anything that tries to be a path rather than silently stripping it.
    if "/" in raw or "\\" in raw or raw.strip() in {".", ".."}:
        raise FileValidationError("The file name must not contain a path.")

    name = unicodedata.normalize("NFC", raw).strip()
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C")  # drop control chars
    name = re.sub(r"[<>:\"|?*]", "_", name)  # characters Windows can't display in names
    name = re.sub(r"\s+", " ", name).strip(" .")
    if not name or "." not in name:
        raise FileValidationError("The file needs an extension such as .pdf or .docx.")
    if len(name) > MAX_FILENAME_LENGTH:
        stem, _, ext = name.rpartition(".")
        name = f"{stem[: MAX_FILENAME_LENGTH - len(ext) - 1]}.{ext}"

    stem, _, ext = name.rpartition(".")
    ext = ext.lower()
    if not stem or stem.lower().split(".")[0] in _RESERVED:
        raise FileValidationError("That file name isn't allowed.")
    if ext not in ALLOWED_TYPES:
        allowed = ", ".join(sorted(ALLOWED_TYPES))
        raise FileValidationError(f"“.{ext}” files aren't allowed. Allowed types: {allowed}.")
    return name, ext


def check_content(ext: str, head: bytes) -> FileType:
    """Check the file's first bytes match its extension."""
    ftype = ALLOWED_TYPES[ext]
    if not head:
        raise FileValidationError("The file is empty.")
    if ftype.signatures:
        if not any(head.startswith(sig) for sig in ftype.signatures):
            raise FileValidationError(f"The file's contents don't look like a {ftype.label} (.{ext}) file.")
    else:
        if b"\x00" in head:
            raise FileValidationError(f"The file's contents don't look like a text (.{ext}) file.")
        try:
            head.decode("utf-8")
        except UnicodeDecodeError as e:
            # A multi-byte character may be cut off at the end of the sniff window.
            if e.start < len(head) - 4:
                raise FileValidationError("Text files must be UTF-8 encoded.") from None
    return ftype


# Office Open XML files are ZIP archives; the first bytes only prove "some ZIP".
# After the upload is stored, confirm it's really a Word/PowerPoint/Excel file.
OOXML_PARTS = {"docx": "word/", "pptx": "ppt/", "xlsx": "xl/"}
MAX_ZIP_ENTRIES = 10_000


def check_office_container(path, ext: str) -> None:
    """Raise FileValidationError unless ``path`` is a real .docx/.pptx/.xlsx file."""
    import zipfile

    prefix = OOXML_PARTS.get(ext)
    if prefix is None:
        return
    label = ALLOWED_TYPES[ext].label
    try:
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise FileValidationError(f"The file doesn't look like a {label} (.{ext}) file.")
            names = {i.filename for i in infos}
    except (zipfile.BadZipFile, OSError):
        raise FileValidationError(f"The file doesn't look like a {label} (.{ext}) file.") from None
    if "[Content_Types].xml" not in names or not any(n.startswith(prefix) for n in names):
        raise FileValidationError(f"The file doesn't look like a {label} (.{ext}) file.")
