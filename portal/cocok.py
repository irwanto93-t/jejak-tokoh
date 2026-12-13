"""Mencocokkan teks berita dengan daftar tokoh."""
from __future__ import annotations

import re


class Pencocok:
    def __init__(self, daftar_tokoh: list[dict]):
        self.aturan = []
        for t in daftar_tokoh:
            # Alias terpanjang dulu agar "Prabowo Subianto" tidak terpotong.
            alias = sorted(set(t["alias"]), key=len, reverse=True)
            pola = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(a) for a in alias) + r")(?!\w)")
            kecuali = [re.compile(re.escape(k), re.IGNORECASE) for k in t.get("kecuali", []) if k]
            self.aturan.append((t["slug"], pola, kecuali))

    def cocokkan(self, *teks: str) -> list[str]:
        gabung = " \n ".join(x for x in teks if x)
        hasil = []
        for slug, pola, kecuali in self.aturan:
            t = gabung
            for k in kecuali:
                t = k.sub(" ", t)
            if pola.search(t):
                hasil.append(slug)
        return hasil
