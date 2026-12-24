import codecs
import os
import re
import uuid
import zipfile
from pathlib import PurePath

from django.conf import settings
from django.core.exceptions import ValidationError


EVIDENCE_TYPES = ("description", "image", "document", "video", "external_link")
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".csv", ".txt"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm"}


def safe_original_filename(value):
    name = PurePath(str(value or "evidence").replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().strip(".")
    return (name or "evidence")[:255]


def evidence_upload_to(instance, filename):
    # The supplied basename is intentionally ignored. Only a validated,
    # allowlisted extension is retained; both directory and basename are random.
    extension = os.path.splitext(safe_original_filename(filename))[1].lower()
    return f"project-management/{instance.submission_id}/{uuid.uuid4().hex}{extension}"


def comment_attachment_upload_to(instance, filename):
    extension = os.path.splitext(safe_original_filename(filename))[1].lower()
    return f"project-management/comments/{instance.comment_id}/{uuid.uuid4().hex}{extension}"


def _read_at(upload, position, length):
    upload.seek(position)
    return upload.read(length)


def _valid_png(upload, size):
    upload.seek(0)
    data = upload.read()
    if len(data) != size or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    import zlib

    offset, width, height, bit_depth, color_type = 8, None, None, None, None
    compressed = bytearray()
    ended = False
    while offset + 12 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4:offset + 8]
        end = offset + 8 + length
        if length > len(data) or end + 4 > len(data):
            return False
        payload = data[offset + 8:end]
        if zlib.crc32(kind + payload) & 0xFFFFFFFF != int.from_bytes(data[end:end + 4], "big"):
            return False
        if offset == 8:
            if kind != b"IHDR" or length != 13:
                return False
            width, height = int.from_bytes(payload[:4], "big"), int.from_bytes(payload[4:8], "big")
            bit_depth, color_type = payload[8], payload[9]
            if not width or not height or bit_depth != 8 or color_type not in (0, 2, 4, 6) or payload[10:] != b"\x00\x00\x00":
                return False
            if width * height > 8_000_000:
                return False
        elif kind == b"IDAT":
            compressed.extend(payload)
            if len(compressed) > size:
                return False
        elif kind == b"IEND":
            if length != 0 or end + 4 != len(data):
                return False
            ended = True
            break
        offset = end + 4
    if not ended or not compressed or width is None or height is None:
        return False
    row_bytes = width * {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    expected = height * (row_bytes + 1)
    if expected > 64 * 1024 * 1024:
        return False
    try:
        decoder = zlib.decompressobj()
        raw = decoder.decompress(bytes(compressed), expected + 1)
        if len(raw) > expected or decoder.unconsumed_tail:
            return False
        raw += decoder.flush()
    except zlib.error:
        return False
    return len(raw) == expected and decoder.eof and all(raw[row * (row_bytes + 1)] <= 4 for row in range(height))


def _valid_jpeg(upload, size):
    if size < 16 or _read_at(upload, 0, 2) != b"\xff\xd8" or _read_at(upload, size - 2, 2) != b"\xff\xd9":
        return False
    position, saw_frame, saw_scan = 2, False, False
    frame_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while position + 4 <= size - 2:
        if _read_at(upload, position, 1) != b"\xff":
            return False
        marker = _read_at(upload, position + 1, 1)[0]
        position += 2
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            return False
        length_data = _read_at(upload, position, 2)
        if len(length_data) != 2:
            return False
        length = int.from_bytes(length_data, "big")
        if length < 2 or position + length > size:
            return False
        if marker in frame_markers:
            frame = _read_at(upload, position + 2, 5)
            if len(frame) != 5 or not int.from_bytes(frame[1:3], "big") or not int.from_bytes(frame[3:5], "big"):
                return False
            saw_frame = True
        position += length
        if marker == 0xDA:
            saw_scan = True
            break
    return saw_frame and saw_scan


def _valid_webp(upload, size):
    header = _read_at(upload, 0, 12)
    if len(header) != 12 or header[:4] != b"RIFF" or header[8:12] != b"WEBP" or int.from_bytes(header[4:8], "little") + 8 != size:
        return False
    offset, found_image = 12, False
    while offset + 8 <= size:
        chunk = _read_at(upload, offset, 8)
        kind, length = chunk[:4], int.from_bytes(chunk[4:8], "little")
        if length <= 0 or offset + 8 + length + (length & 1) > size:
            return False
        found_image |= kind in (b"VP8 ", b"VP8L", b"VP8X")
        offset += 8 + length + (length & 1)
    return found_image and offset == size


def _valid_pdf(upload, size):
    tail = _read_at(upload, max(0, size - 2048), min(2048, size))
    return size >= 16 and _read_at(upload, 0, 5) == b"%PDF-" and tail.rstrip().endswith(b"%%EOF")


def _valid_office_zip(upload, extension, size):
    try:
        upload.seek(0)
        with zipfile.ZipFile(upload) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if len(entries) > 2000 or sum(entry.file_size for entry in entries) > 100 * 1024 * 1024:
                return False
            content_types_info = archive.getinfo("[Content_Types].xml")
            if content_types_info.file_size > 1024 * 1024:
                return False
            if any(entry.flag_bits & 0x1 or ".." in PurePath(entry.filename).parts for entry in entries):
                return False
            if any(name.lower().endswith(("vbaproject.bin", ".exe", ".dll")) for name in names):
                return False
            content_types = archive.read("[Content_Types].xml").lower()
            if b"macroenabled" in content_types or b"vbaproject" in content_types:
                return False
            if extension == ".docx":
                return "word/document.xml" in names and "word/vbaData.xml" not in names
            return "xl/workbook.xml" in names and "xl/vbaProject.bin" not in names
    except (OSError, KeyError, zipfile.BadZipFile, RuntimeError):
        return False


def _valid_utf8_text(upload, size):
    if size == 0:
        return False
    decoder = codecs.getincrementaldecoder("utf-8")("strict")
    try:
        upload.seek(0)
        for chunk in upload.chunks(64 * 1024):
            if b"\x00" in chunk:
                return False
            decoder.decode(chunk)
        decoder.decode(b"", final=True)
        return True
    except UnicodeDecodeError:
        return False


def validate_evidence_file(upload, evidence_type, max_size):
    """Inspect bytes and container structure without trusting client MIME data."""
    size = getattr(upload, "size", None)
    if not isinstance(size, int) or size <= 0:
        raise ValidationError("The uploaded file is empty or unreadable.")
    if size > max_size:
        raise ValidationError(f"This file exceeds the configured {max_size} byte limit.")

    filename = safe_original_filename(getattr(upload, "name", ""))
    extension = os.path.splitext(filename)[1].lower()
    content_type = None
    try:
        if evidence_type == "image":
            if extension not in IMAGE_EXTENSIONS:
                raise ValidationError("Choose a JPEG, PNG or WebP image.")
            if extension in {".jpg", ".jpeg"} and _valid_jpeg(upload, size):
                content_type = "image/jpeg"
            elif extension == ".png" and _valid_png(upload, size):
                content_type = "image/png"
            elif extension == ".webp" and _valid_webp(upload, size):
                content_type = "image/webp"
        elif evidence_type == "video":
            if extension not in VIDEO_EXTENSIONS:
                raise ValidationError("Choose an MP4 or WebM video.")
            head = _read_at(upload, 0, 64 * 1024)
            if extension == ".mp4" and _valid_mp4_container(upload, size):
                content_type = "video/mp4"
            elif extension == ".webm" and head.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in head.lower() and b"\x18\x53\x80\x67" in head:
                content_type = "video/webm"
        elif evidence_type == "document":
            if extension not in DOCUMENT_EXTENSIONS:
                raise ValidationError("This document format is not allowed.")
            if extension == ".pdf" and _valid_pdf(upload, size):
                content_type = "application/pdf"
            elif extension in {".docx", ".xlsx"} and _valid_office_zip(upload, extension, size):
                content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if extension == ".docx" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            elif extension == ".csv" and _valid_utf8_text(upload, size):
                content_type = "text/csv"
            elif extension == ".txt" and _valid_utf8_text(upload, size):
                content_type = "text/plain"
    finally:
        upload.seek(0)

    if not content_type:
        raise ValidationError("The file content does not match an allowed format.")
    return {"original_filename": filename, "content_type": content_type, "size": size}


def _valid_mp4_container(upload, size):
    position, found, count = 0, set(), 0
    while position + 8 <= size and count < 100_000:
        header = _read_at(upload, position, 16)
        if len(header) < 8:
            return False
        box_size = int.from_bytes(header[:4], "big")
        kind, header_size = header[4:8], 8
        if box_size == 1:
            if len(header) < 16:
                return False
            box_size = int.from_bytes(header[8:16], "big")
            header_size = 16
        elif box_size == 0:
            return False
        if box_size < header_size or position + box_size > size:
            return False
        if kind == b"ftyp":
            if box_size < 16:
                return False
            brand = _read_at(upload, position + 8, 4)
            if brand in (b"MZ\x90\x00", b"\x7fELF"):
                return False
        if kind in (b"ftyp", b"moov", b"mdat"):
            found.add(kind)
        position += box_size
        count += 1
    return found == {b"ftyp", b"moov", b"mdat"} and position == size


def policy_size_limits():
    return {
        "image": settings.PROJECT_MANAGEMENT_UPLOAD_MAX_IMAGE_BYTES,
        "document": settings.PROJECT_MANAGEMENT_UPLOAD_MAX_DOCUMENT_BYTES,
        "video": settings.PROJECT_MANAGEMENT_UPLOAD_MAX_VIDEO_BYTES,
    }


def system_default_policy_snapshot():
    return {
        "policy_id": None,
        "version": 0,
        "name": "System default",
        "allowed_evidence_types": ["description"],
        "required_evidence_types": ["description"],
        "requirement_groups": [],
        "minimum_description_length": 20,
        "maximum_attachment_count": settings.PROJECT_MANAGEMENT_UPLOAD_MAX_ATTACHMENTS,
        "maximum_file_size_bytes": policy_size_limits(),
        "review_required": True,
        "reviewer_rule": "project_manager",
    }
