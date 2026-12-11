# Copyright (C) 2026 Dante Noronha de Mello Franco — GPL-2.0-or-later
"""Reduz o ícone do app para 64x64 (ferramenta de desenvolvimento, fora do zip)."""
import sys

from PIL import Image


def main(origem, destino):
    img = Image.open(origem)
    print("original:", img.size, img.mode)
    img = img.convert("RGBA").resize((64, 64), Image.LANCZOS)
    img.save(destino, optimize=True)
    print("gravado:", destino, img.size)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
