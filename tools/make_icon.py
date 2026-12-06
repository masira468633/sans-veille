"""Génère icon.ico (icône de l'application) sans dépendance externe.

Rendu vectoriel supersamplé : carré arrondi vert menthe + symbole power sombre.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

ACCENT = (0x34, 0xD3, 0x99)
GLYPH = (0x0A, 0x0C, 0x11)
SIZES = (16, 24, 32, 48, 64, 128, 256)
SS = 4  # facteur de supersampling


def _sample(u: float, v: float) -> tuple[int, int, int, int]:
    """Couleur RGBA d'un point dans [-1, 1]² (v vers le haut)."""
    # Carré arrondi.
    half, radius = 1.0, 0.46
    if abs(u) <= half - radius or abs(v) <= half - radius:
        inside = abs(u) <= half and abs(v) <= half
    else:
        inside = math.hypot(abs(u) - (half - radius), abs(v) - (half - radius)) <= radius
    if not inside:
        return 0, 0, 0, 0

    # Symbole power : anneau ouvert en haut + barre verticale.
    dist = math.hypot(u, v)
    angle = math.degrees(math.atan2(v, u)) % 360
    on_ring = 0.44 <= dist <= 0.62 and not 62 <= angle <= 118
    on_bar = abs(u) <= 0.085 and -0.06 <= v <= 0.82
    if on_ring or on_bar:
        return (*GLYPH, 255)
    return (*ACCENT, 255)


def _image(size: int) -> bytes:
    big = size * SS
    pixels = []
    for y in range(big):
        v = 1.0 - 2.0 * (y + 0.5) / big
        for x in range(big):
            u = 2.0 * (x + 0.5) / big - 1.0
            pixels.append(_sample(u, v))

    out = bytearray()
    for y in range(size):
        for x in range(size):
            acc_r = acc_g = acc_b = acc_a = 0
            for sy in range(SS):
                base = (y * SS + sy) * big + x * SS
                for sx in range(SS):
                    r, g, b, a = pixels[base + sx]
                    acc_r += r * a
                    acc_g += g * a
                    acc_b += b * a
                    acc_a += a
            if acc_a == 0:
                out += b"\x00\x00\x00\x00"
            else:
                out += bytes((
                    acc_r // acc_a,
                    acc_g // acc_a,
                    acc_b // acc_a,
                    acc_a // (SS * SS),
                ))
    return bytes(out)


def _dib(size: int) -> bytes:
    """Image 32 bits au format DIB (BGRA, lignes de bas en haut) + masque AND."""
    raw = _image(size)
    xor = bytearray()
    for y in range(size - 1, -1, -1):
        row = raw[y * size * 4:(y + 1) * size * 4]
        for i in range(0, len(row), 4):
            r, g, b, a = row[i:i + 4]
            xor += bytes((b, g, r, a))
    mask_stride = ((size + 31) // 32) * 4
    mask = bytes(mask_stride * size)
    header = struct.pack(
        "<IiiHHIIiiII",
        40, size, size * 2, 1, 32, 0, len(xor) + len(mask), 0, 0, 0, 0,
    )
    return header + bytes(xor) + mask


def main() -> None:
    images = [_dib(size) for size in SIZES]
    count = len(images)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries, payload = [], b""
    for size, data in zip(SIZES, images):
        entries.append(struct.pack(
            "<BBBBHHII",
            size % 256, size % 256, 0, 0, 1, 32, len(data), offset,
        ))
        payload += data
        offset += len(data)

    out = Path(__file__).resolve().parent.parent / "icon.ico"
    out.write_bytes(header + b"".join(entries) + payload)
    print(f"icon.ico écrit ({out.stat().st_size} octets, {count} tailles)")


if __name__ == "__main__":
    main()
