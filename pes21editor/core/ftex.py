"""Fox Engine FTEX texture decoder & encoder (PES 2018-2021 / Football Life)."""

import io
import struct
import zlib

from PIL import Image


def mip0(b: bytes) -> tuple[int, int, int, bytes]:
    if b[:4] != b"FTEX":
        raise ValueError("not an FTEX texture")
    fmt, w, h = struct.unpack_from("<HHH", b, 8)
    off, size, packed, idx, ftexs, chunks = struct.unpack_from("<IIIBBH", b, 64)
    if ftexs != 0:
        raise ValueError("texture data is in a separate .ftexs file")
    out = bytearray()
    for c in range(max(chunks, 1)):
        if chunks == 0:
            out += b[off:off + packed]
            break
        cs, ds, co = struct.unpack_from("<HHI", b, off + 8 * c)
        start = off + (co & 0x7FFFFFFF)
        raw = b[start:start + cs]
        if co & 0x80000000:
            out += raw
        else:
            try:
                out += zlib.decompress(raw)
            except zlib.error:
                out += raw
    return fmt, w, h, bytes(out[:size])


def _dds(w: int, h: int, fourcc: bytes, data: bytes, dxgi_format: int | None = None) -> bytes:
    if dxgi_format is not None:
        pf = struct.pack("<II4sIIIII", 32, 4, b"DX10", 0, 0, 0, 0, 0)
        head = struct.pack("<4sIIIIIII", b"DDS ", 124, 0x1007 | 0x80000, h, w, len(data), 0, 1)
        dx10 = struct.pack("<IIIII", dxgi_format, 3, 0, 1, 0)
        return head + b"\0" * 44 + pf + struct.pack("<IIIII", 0x1000, 0, 0, 0, 0) + dx10 + data
    pf = struct.pack("<II4sIIIII", 32, 4, fourcc, 0, 0, 0, 0, 0)
    head = struct.pack("<4sIIIIIII", b"DDS ", 124, 0x1007 | 0x80000, h, w, len(data), 0, 1)
    return head + b"\0" * 44 + pf + struct.pack("<IIIII", 0x1000, 0, 0, 0, 0) + data


def to_image(b: bytes) -> Image.Image:
    """Decode FTEX bytes (BGRA8888, DXT1/3/5, BC4/5/6H/7) to an RGBA PIL Image."""
    fmt, w, h, data = mip0(b)
    n = w * h
    if fmt == 0 or len(data) >= n * 4:
        return Image.frombytes("RGBA", (w, h), data[:n * 4], "raw", "BGRA")
    if fmt in (1, 2):
        return Image.open(io.BytesIO(_dds(w, h, b"DXT1", data))).convert("RGBA")
    if fmt == 3:
        return Image.open(io.BytesIO(_dds(w, h, b"DXT3", data))).convert("RGBA")
    if fmt == 4:
        return Image.open(io.BytesIO(_dds(w, h, b"DXT5", data))).convert("RGBA")
    if fmt == 8:
        return Image.open(io.BytesIO(_dds(w, h, b"DX10", data, dxgi_format=80))).convert("RGBA")
    if fmt == 9:
        return Image.open(io.BytesIO(_dds(w, h, b"DX10", data, dxgi_format=83))).convert("RGBA")
    if fmt == 10:
        return Image.open(io.BytesIO(_dds(w, h, b"DX10", data, dxgi_format=95))).convert("RGBA")
    if fmt == 11:
        # Fox Engine fmt=11 = DXGI_FORMAT_BC7_UNORM (98)
        return Image.open(io.BytesIO(_dds(w, h, b"DX10", data, dxgi_format=98))).convert("RGBA")
    fourcc = b"DXT1" if len(data) * 2 <= n else b"DXT5"
    return Image.open(io.BytesIO(_dds(w, h, fourcc, data))).convert("RGBA")


# Header bytes 4..31 of a kit the game loads fine (version 2.03), as PES KitLab and EZ KITMAKER write them.
_KIT_HEADER = bytes([0x85, 0xEB, 0x01, 0x40, 0, 0, 0, 0, 0, 0, 0x01, 0x00, 0x01, 0x02, 0x11, 0x00,
                     0, 0, 0, 0, 0, 0, 0, 0, 0x03, 0, 0, 0])
_CHUNK = 0x4000


def _dxt5(img: Image.Image) -> bytes:
    b = io.BytesIO()
    img.save(b, "DDS", pixel_format="DXT5")  # Pillow >= 11.2
    return b.getvalue()[128:]


def _pack_mip(data: bytes) -> tuple[bytes, int]:
    table, body = bytearray(), bytearray()
    parts = [data[i:i + _CHUNK] for i in range(0, len(data), _CHUNK)]
    for part in parts:
        comp = zlib.compress(part, 9)
        if len(comp) >= len(part):
            comp = part
        table += struct.pack("<HHI", len(comp), len(part), 8 * len(parts) + len(body))
        body += comp
    return bytes(table + body), len(parts)


def from_image(img: Image.Image) -> bytes:
    """Encode a PIL Image into an FTEX the game loads: v2.03, DXT5, full mip chain.

    Never write kits uncompressed (format 0, one mip): the game crashes (c0000005 in msvcrt) when such a
    kit is picked. Same layout as EZ KITMAKER's kitgen/ftexgame.py."""
    img = img.convert("RGBA")
    w, h = (max(4, (v + 3) // 4 * 4) for v in img.size)
    if (w, h) != img.size:
        img = img.resize((w, h), Image.LANCZOS)
    levels = []
    for _ in range(max(min(w, h).bit_length() - 2, 1)):
        levels.append(_dxt5(img))
        if img.size[0] > 4 and img.size[1] > 4:
            img = img.resize((img.size[0] // 2, img.size[1] // 2), Image.BOX)
    head = bytearray(64 + 16 * len(levels))
    head[:4] = b"FTEX"
    head[4:4 + len(_KIT_HEADER)] = _KIT_HEADER
    struct.pack_into("<HHHHB", head, 8, 4, w, h, 1, len(levels))
    body = bytearray()
    for n, level in enumerate(levels):
        blob, chunks = _pack_mip(level)
        struct.pack_into("<IIIBBH", head, 64 + 16 * n, len(head) + len(body), len(level), len(blob), n, 0, chunks)
        body += blob
    return bytes(head + body)


def is_unsafe_kit(b: bytes) -> bool:
    """True for a texture our older versions wrote: v2.04, uncompressed, a single mip."""
    return (len(b) > 64 and b[:4] == b"FTEX" and struct.unpack_from("<f", b, 4)[0] > 2.035
            and struct.unpack_from("<H", b, 8)[0] == 0 and b[16] == 1)


def safe_kit(b: bytes) -> bytes:
    """``b`` re-encoded with :func:`from_image` if it is one of those; any other file comes back untouched."""
    return from_image(to_image(b)) if is_unsafe_kit(b) else b


def load_any_image(data: bytes) -> Image.Image:
    """Decode FTEX, DDS, or PNG/JPEG bytes into an RGBA PIL Image."""
    if data[:4] == b"FTEX":
        return to_image(data)
    return Image.open(io.BytesIO(data)).convert("RGBA")
