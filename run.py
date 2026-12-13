#!/usr/bin/env python3
"""Perintah portal:
  python run.py ambil        ambil RSS, cocokkan tokoh, perbarui data/
  python run.py foto         ambil foto tokoh berlisensi bebas dari Wikimedia Commons
  python run.py bangun       bangun situs statis ke public/
  python run.py cek-sumber   uji semua URL RSS (termasuk yang nonaktif)
  python run.py sampel [N]   buat CSV sampel acak untuk cek akurasi mingguan
"""
import csv
import json
import random
import sys
from datetime import timedelta
from pathlib import Path

from portal import ambil, bangun, foto
from portal.feed import ambil_url, parse_feed

AKAR = Path(__file__).resolve().parent
CONFIG, DATA, PUBLIK, STATIS = AKAR / "config", AKAR / "data", AKAR / "public", AKAR / "static"


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "ambil":
        hasil = ambil.jalankan(CONFIG, DATA)
        print(f"Berita baru: {hasil['baru']} · total arsip: {hasil['total']} · feed: {hasil['feed']}")
        for u in hasil["feed_gagal"]:
            print(f"  ! gagal: {u}")
        # Gagal total (semua feed error) dianggap error agar terlihat di GitHub Actions.
        return 1 if hasil["feed"] and len(hasil["feed_gagal"]) == hasil["feed"] else 0
    if cmd == "foto":
        h = foto.jalankan(CONFIG, DATA)
        print(f"Foto baru: {h['baru'] or '-'}")
        for x in h["tanpa_foto"]:
            print(f"  tanpa foto: {x}")
        for g in h["galat"]:
            print(f"  ! {g}")
        return 0
    if cmd == "bangun":
        n = bangun.Situs(CONFIG, DATA, PUBLIK, STATIS).tulis()
        print(f"{n} halaman ditulis ke {PUBLIK}")
        return 0
    if cmd == "cek-sumber":
        sumber = json.loads((CONFIG / "sumber.json").read_text(encoding="utf-8"))["sumber"]
        for s in sumber:
            for u in s["rss"]:
                try:
                    items = parse_feed(ambil_url(u))
                    print(f"OK    {s['id']:<14} {len(items):>3} item  {u}")
                except Exception as e:
                    print(f"GAGAL {s['id']:<14} {type(e).__name__}: {e}  {u}")
            if not s["rss"]:
                print(f"KOSONG {s['id']:<13} belum ada URL RSS")
        return 0
    if cmd == "sampel":
        n = int(argv[2]) if len(argv) > 2 else 30
        artikel = json.loads((DATA / "artikel.json").read_text(encoding="utf-8"))
        batas = (ambil.sekarang() - timedelta(days=7)).isoformat()
        pasangan = [(t, a) for a in artikel if a["terbit"] >= batas for t in a["tokoh"]]
        pilih = random.sample(pasangan, min(n, len(pasangan)))
        out = AKAR / f"sampel-{ambil.sekarang():%Y-%m-%d}.csv"
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["tokoh", "judul", "ringkasan", "sumber", "link", "benar (y/n)"])
            for t, a in pilih:
                w.writerow([t, a["judul"], a["ringkasan"], a["sumber"], a["link"], ""])
        print(f"{len(pilih)} baris ditulis ke {out}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
