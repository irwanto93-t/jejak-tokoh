"""Membangun situs statis dari data/artikel.json ke folder public/."""
from __future__ import annotations

import json
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from html import escape as e
from pathlib import Path

WIB = timezone(timedelta(hours=7))
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def _wib(iso: str) -> datetime:
    return datetime.fromisoformat(iso).astimezone(WIB)


def tgl_pendek(iso: str) -> str:
    d = _wib(iso)
    return f"{d.day} {BULAN[d.month - 1]} {d.year}, {d:%H.%M} WIB"


def tgl_hari(d) -> str:
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}"


def inisial(nama: str) -> str:
    bag = [b for b in nama.split() if b[:1].isalpha()]
    return (bag[0][0] + (bag[-1][0] if len(bag) > 1 else "")).upper()


class Situs:
    def __init__(self, config: Path, data: Path, keluar: Path, statis: Path, waktu: datetime | None = None):
        self.situs = json.loads((config / "situs.json").read_text(encoding="utf-8"))
        self.tokoh = json.loads((config / "tokoh.json").read_text(encoding="utf-8"))["tokoh"]
        sm = json.loads((config / "sumber.json").read_text(encoding="utf-8"))
        self.kriteria, self.sumber = sm.get("kriteria", []), sm["sumber"]
        self.nama_sumber = {s["id"]: s["nama"] for s in self.sumber}
        p = data / "artikel.json"
        self.artikel = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        p = data / "status.json"
        self.status = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        self.keluar, self.statis, self.data = keluar, statis, data
        self.waktu = waktu or datetime.now(timezone.utc)
        self.per_tokoh = defaultdict(list)
        for a in self.artikel:
            for slug in a["tokoh"]:
                self.per_tokoh[slug].append(a)
        self.slug_nama = {t["slug"]: t["nama"] for t in self.tokoh}

    # ---------- potongan HTML ----------
    def halaman(self, judul: str, isi: str, akar: str, aktif: str = "") -> str:
        s = self.situs
        nav = lambda href, label, key: f'<a href="{akar}{href}"{" aria-current=page" if aktif == key else ""}>{label}</a>'
        return f"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(judul)}</title><meta name="description" content="{e(s['tagline'])}">
<link rel="stylesheet" href="{akar}static/gaya.css"><link rel="alternate" type="application/json" href="{akar}data/artikel.json">
</head><body>
<header class="kop"><div class="lebar">
<a class="merek" href="{akar}index.html"><span class="logo">JT</span>{e(s['nama'])}</a>
<nav>{nav('index.html', 'Tokoh', 'beranda')}{nav('terbaru.html', 'Terbaru', 'terbaru')}{nav('metodologi.html', 'Metodologi', 'metodologi')}</nav>
</div></header>
<main class="lebar">{isi}</main>
<footer class="lebar kaki"><p>{e(s['nama'])} hanya menampilkan judul dan cuplikan; hak cipta artikel milik masing-masing media. Diperbarui otomatis · terakhir {e(tgl_pendek(self.waktu.isoformat()))}.</p>
<p>{e(s['kontak_koreksi'])}{f' <a href="{e(s["tautan_koreksi"])}">Laporkan</a>' if s.get('tautan_koreksi') else ''}</p></footer>
<script src="{akar}static/app.js"></script>{self.analitik()}</body></html>"""

    def analitik(self) -> str:
        kode = self.situs.get("goatcounter", "").strip()
        if not kode or not kode.replace("-", "").isalnum():
            return ""
        return f'<script data-goatcounter="https://{e(kode)}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'

    def kartu_artikel(self, a: dict, akar: str, tampil_tokoh=True) -> str:
        chips = ""
        if tampil_tokoh:
            chips = "".join(f'<a class="chip" href="{akar}tokoh/{t}.html">{e(self.slug_nama.get(t, t))}</a>' for t in a["tokoh"])
            chips = f'<div class="chips">{chips}</div>'
        ringkas = f'<p class="ringkas">{e(a["ringkasan"])}</p>' if a.get("ringkasan") else ""
        return (f'<article class="berita" data-sumber="{e(a["sumber"])}" data-cari="{e((a["judul"] + " " + a.get("ringkasan", "")).lower())}">'
                f'<div class="meta"><span class="src">{e(self.nama_sumber.get(a["sumber"], a["sumber"]))}</span>'
                f'<time datetime="{e(a["terbit"])}">{e(tgl_pendek(a["terbit"]))}</time></div>'
                f'<h3><a href="{e(a["link"])}" target="_blank" rel="noopener nofollow">{e(a["judul"])}</a></h3>'
                f'{ringkas}{chips}</article>')

    def daftar_per_hari(self, artikel: list[dict], akar: str, tampil_tokoh=True) -> str:
        out, hari_ini = [], None
        for a in artikel:
            h = _wib(a["terbit"]).date()
            if h != hari_ini:
                if hari_ini is not None:
                    out.append("</section>")
                out.append(f'<section class="hari"><h4 class="tgl">{e(tgl_hari(h))}</h4>')
                hari_ini = h
            out.append(self.kartu_artikel(a, akar, tampil_tokoh))
        if hari_ini is not None:
            out.append("</section>")
        return "".join(out) or '<p class="kosong">Belum ada berita.</p>'

    def grafik(self, artikel: list[dict], hari=30) -> str:
        akhir = self.waktu.astimezone(WIB).date()
        hit = Counter(_wib(a["terbit"]).date() for a in artikel)
        nilai = [hit.get(akhir - timedelta(days=i), 0) for i in range(hari - 1, -1, -1)]
        maks = max(nilai) or 1
        lebar, tinggi, gap = 8, 48, 2
        bar = "".join(
            f'<rect x="{i * (lebar + gap)}" y="{tinggi - max(2, v / maks * tinggi):.1f}" width="{lebar}" height="{max(2, v / maks * tinggi):.1f}" rx="1.5"'
            f'{" class=nol" if v == 0 else ""}><title>{e(tgl_hari(akhir - timedelta(days=hari - 1 - i)))}: {v} berita</title></rect>'
            for i, v in enumerate(nilai))
        return (f'<svg class="grafik" preserveAspectRatio="none" viewBox="0 0 {hari * (lebar + gap) - gap} {tinggi}" role="img" '
                f'aria-label="Jumlah berita per hari, {hari} hari terakhir">{bar}</svg>')

    def hitung(self, artikel, hari):
        batas = (self.waktu - timedelta(days=hari)).isoformat()
        return sum(1 for a in artikel if a["terbit"] >= batas)

    # ---------- halaman ----------
    def beranda(self) -> str:
        urut = sorted(self.tokoh, key=lambda t: (-self.hitung(self.per_tokoh[t["slug"]], 7), t["nama"]))
        kartu = []
        for t in urut:
            ar = self.per_tokoh[t["slug"]]
            terbaru = (f'<p class="terbaru">{e(ar[0]["judul"])}</p>' if ar else '<p class="terbaru kosong">Belum ada berita.</p>')
            kartu.append(
                f'<a class="tokoh" href="tokoh/{e(t["slug"])}.html" data-cari="{e((t["nama"] + " " + " ".join(t["alias"]) + " " + t.get("partai", "")).lower())}">'
                f'<div class="atas"><span class="ava">{e(inisial(t["nama"]))}</span><div><h3>{e(t["nama"])}</h3>'
                f'<p class="jab">{e(t.get("jabatan", ""))}</p></div></div>'
                f'{self.grafik(ar, 14)}'
                f'<div class="angka"><span><b>{self.hitung(ar, 7)}</b> berita · 7 hari</span><span>{len(ar)} total</span></div>'
                f'{terbaru}</a>')
        isi = (f'<section class="pembuka"><h1>{e(self.situs["tagline"])}</h1>'
               f'<p>{len(self.tokoh)} tokoh · {len([s for s in self.sumber if s.get("aktif")])} media · '
               f'{len(self.artikel)} berita terarsip. <a href="metodologi.html">Bagaimana kami memilih sumber →</a></p>'
               f'<input class="cari" type="search" placeholder="Cari tokoh atau partai…" aria-label="Cari tokoh" data-target=".tokoh"></section>'
               f'<div class="grid">{"".join(kartu)}</div>')
        return self.halaman(self.situs["nama"], isi, "", "beranda")

    def filter_sumber(self, artikel) -> str:
        c = Counter(a["sumber"] for a in artikel)
        if not c:
            return ""
        tombol = "".join(f'<button type="button" data-sumber="{e(s)}">{e(self.nama_sumber.get(s, s))} <span>{n}</span></button>'
                         for s, n in c.most_common())
        return f'<div class="filter" role="group" aria-label="Saring media"><button type="button" data-sumber="" aria-pressed="true">Semua <span>{len(artikel)}</span></button>{tombol}</div>'

    def halaman_tokoh(self, t: dict) -> str:
        ar = self.per_tokoh[t["slug"]]
        rekan = Counter(s for a in ar for s in a["tokoh"] if s != t["slug"]).most_common(5)
        rekan_html = "".join(f'<a class="chip" href="{e(s)}.html">{e(self.slug_nama.get(s, s))} <span>{n}</span></a>' for s, n in rekan)
        isi = (f'<p class="remah"><a href="../index.html">← Semua tokoh</a></p>'
               f'<section class="profil"><span class="ava besar">{e(inisial(t["nama"]))}</span><div>'
               f'<h1>{e(t["nama"])}</h1><p class="jab">{e(t.get("jabatan", ""))}{" · " + e(t["partai"]) if t.get("partai") else ""}</p>'
               f'<p class="alias">Dicocokkan dengan: {", ".join(f"<code>{e(a)}</code>" for a in t["alias"])}</p></div></section>'
               f'<section class="statistik"><div><b>{self.hitung(ar, 1)}</b><span>24 jam</span></div><div><b>{self.hitung(ar, 7)}</b><span>7 hari</span></div>'
               f'<div><b>{self.hitung(ar, 30)}</b><span>30 hari</span></div><div class="lebar-grafik">{self.grafik(ar, 30)}<span>30 hari terakhir</span></div></section>'
               + (f'<section class="rekan"><h2>Sering muncul bersama</h2><div class="chips">{rekan_html}</div></section>' if rekan else "")
               + f'<section class="alur"><div class="alat"><h2>Berita</h2><input class="cari" type="search" placeholder="Cari dalam berita…" aria-label="Cari berita" data-target=".berita"></div>'
               f'{self.filter_sumber(ar)}{self.daftar_per_hari(ar, "../", tampil_tokoh=True)}</section>')
        return self.halaman(f'{t["nama"]} — {self.situs["nama"]}', isi, "../")

    def terbaru(self) -> str:
        ar = self.artikel[:150]
        isi = (f'<section class="pembuka kecil"><h1>Berita terbaru</h1><p>150 berita terakhir yang menyebut tokoh mana pun.</p></section>'
               f'<section class="alur">{self.filter_sumber(ar)}{self.daftar_per_hari(ar, "")}</section>')
        return self.halaman(f'Terbaru — {self.situs["nama"]}', isi, "", "terbaru")

    def metodologi(self) -> str:
        baris = []
        for s in self.sumber:
            st = [v for v in self.status.values() if v.get("sumber") == s["id"]]
            if not s.get("aktif"):
                kondisi = '<span class="lampu abu">Nonaktif</span>'
            elif not st:
                kondisi = '<span class="lampu abu">Belum dicek</span>'
            elif any(v.get("galat") for v in st):
                kondisi = '<span class="lampu merah">Bermasalah</span>'
            else:
                kondisi = '<span class="lampu hijau">Normal</span>'
            jml = sum(1 for a in self.artikel if a["sumber"] == s["id"])
            ket = f'<br><small>{e(s["keterangan"])}</small>' if s.get("keterangan") else ""
            baris.append(f'<tr><td><a href="{e(s["situs"])}" rel="noopener">{e(s["nama"])}</a>{ket}</td><td>{e(s.get("pemilik", ""))}</td><td>{jml}</td><td>{kondisi}</td></tr>')
        krit = "".join(f"<li>{e(k)}</li>" for k in self.kriteria)
        isi = f"""<section class="pembuka kecil"><h1>Metodologi</h1><p>Cara portal ini bekerja, supaya Anda bisa menilai sendiri.</p></section>
<div class="prosa">
<h2>1. Sumber berita</h2><p>Kami hanya mengambil berita dari media yang memenuhi kriteria berikut:</p><ol>{krit}</ol>
<table class="tabel"><thead><tr><th>Media</th><th>Pemilik</th><th>Berita terarsip</th><th>Status feed</th></tr></thead><tbody>{''.join(baris)}</tbody></table>
<h2>2. Pengelompokan</h2><p>Setiap 30 menit sistem membaca RSS resmi tiap media. Judul dan cuplikan berita dicocokkan dengan daftar nama dan alias tokoh (per kata utuh, peka huruf besar). Satu berita bisa masuk ke beberapa tokoh. Tidak ada penilaian sentimen atau opini otomatis.</p>
<p>Pencocokan nama bisa keliru, misalnya untuk nama yang dipakai lebih dari satu orang. Kami memeriksa sampel acak setiap minggu dan memperbaiki daftar alias.</p>
<h2>3. Yang tidak kami lakukan</h2><ul><li>Tidak menyalin isi artikel: hanya judul, cuplikan singkat, dan tautan ke media asli.</li><li>Tidak mengurutkan berdasarkan "baik" atau "buruk".</li><li>Tidak menerima pesanan untuk menambah atau menghapus berita.</li></ul>
<h2>4. Koreksi</h2><p>{e(self.situs['kontak_koreksi'])}</p>
</div>"""
        return self.halaman(f'Metodologi — {self.situs["nama"]}', isi, "", "metodologi")

    def tulis(self):
        if self.keluar.exists():
            shutil.rmtree(self.keluar)
        (self.keluar / "tokoh").mkdir(parents=True)
        shutil.copytree(self.statis, self.keluar / "static")
        (self.keluar / "data").mkdir()
        if (self.data / "artikel.json").exists():
            shutil.copy(self.data / "artikel.json", self.keluar / "data" / "artikel.json")
        (self.keluar / "index.html").write_text(self.beranda(), encoding="utf-8")
        (self.keluar / "terbaru.html").write_text(self.terbaru(), encoding="utf-8")
        (self.keluar / "metodologi.html").write_text(self.metodologi(), encoding="utf-8")
        for t in self.tokoh:
            (self.keluar / "tokoh" / f'{t["slug"]}.html').write_text(self.halaman_tokoh(t), encoding="utf-8")
        (self.keluar / ".nojekyll").write_text("")
        return len(self.tokoh) + 3
