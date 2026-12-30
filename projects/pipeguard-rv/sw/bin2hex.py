#!/usr/bin/env python3
"""Convert compiled RV32I .text and .data binaries to $readmemh hex files."""

import argparse
import struct
from pathlib import Path


def write_imem_hex(bin_path: Path, hex_path: Path, depth: int = 256) -> int:
    raw = bin_path.read_bytes()
    if len(raw) > depth * 4:
        raise ValueError(f"{bin_path} is {len(raw)} bytes, exceeds IMEM ({depth * 4} bytes)")
    if len(raw) % 4 != 0:
        raw += b"\x00" * (4 - (len(raw) % 4))
    words = [struct.unpack("<I", raw[i : i + 4])[0] for i in range(0, len(raw), 4)]
    # Pad unused words with RV32I NOP (0x00000013)
    while len(words) < depth:
        words.append(0x00000013)
    hex_path.write_text("\n".join(f"{w:08x}" for w in words) + "\n")
    return len(raw) // 4


def write_dmem_hex(bin_path: Path, hex_path: Path, base_addr: int = 0x280, size: int = 1024) -> int:
    raw = bin_path.read_bytes() if bin_path.exists() else b""
    if base_addr + len(raw) > size:
        raise ValueError(
            f"{bin_path} ({len(raw)} B at 0x{base_addr:x}) exceeds DMEM ({size} B)"
        )
    mem = bytearray(size)
    mem[base_addr : base_addr + len(raw)] = raw
    hex_path.write_text("\n".join(f"{b:02x}" for b in mem) + "\n")
    return len(raw)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--imem-bin", required=True, type=Path)
    ap.add_argument("--dmem-bin", required=True, type=Path)
    ap.add_argument("--imem-hex", required=True, type=Path)
    ap.add_argument("--dmem-hex", required=True, type=Path)
    ap.add_argument("--dmem-base", default=0x280, type=lambda x: int(x, 0))
    args = ap.parse_args()

    n_words = write_imem_hex(args.imem_bin, args.imem_hex)
    n_bytes = write_dmem_hex(args.dmem_bin, args.dmem_hex, base_addr=args.dmem_base)
    print(f"Generated {args.imem_hex.name} ({n_words} insns) + {args.dmem_hex.name} ({n_bytes} init bytes)")


if __name__ == "__main__":
    main()
