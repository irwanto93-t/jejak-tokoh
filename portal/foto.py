"""Mengambil foto tokoh berlisensi bebas dari Wikimedia Commons (lewat artikel Wikipedia bahasa Indonesia).

Hanya berkas yang ada di Commons dengan lisensi CC atau domain publik yang dipakai.
Hasil disimpan di data/foto/<slug>.jpg dan metadatanya (penulis, lisensi, tautan) di data/foto/foto.json.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .feed import bersihkan

UA = "JejakTokohBot/0.1 (agregator berita statis; foto dengan atribusi)"
WIKI = "https://id.wikipedia.org/api/rest_v1/page/summary/"
COMMONS = "https://commons.wikimedia.org/w/api.php"
LEBAR = 240
COBA_LAGI_HARI = 7
LISENSI_OK = re.compile(r"^(CC0|CC BY|CC-BY|Public domain|PD)", re.IGNORECASE)


def _get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3 * 1024 * 1024)


def nama_berkas(url_gambar: str) -> str | None:
    """'https://upload.wikimedia.org/wikipedia/commons/a/ab/Foo_bar.jpg' -> 'Foo_bar.jpg' (hanya Commons)."""
    p = urllib.parse.urlsplit(url_gambar)
    bag = p.path.split("/")
    if p.netloc != "upload.wikimedia.org" or "commons" not in bag:
        return None
    if "thumb" in bag:  # .../commons/thumb/a/ab/Foo.jpg/240px-Foo.jpg
        i = bag.index("thumb")
        return urllib.parse.unquote(bag[i + 3]) if len(bag) > i + 3 else None
    return urllib.parse.unquote(bag[-1])


def info_berkas(berkas: str, get=_get) -> dict | None:
    q = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "imageinfo", "titles": f"File:{berkas}",
                                "iiprop": "url|extmetadata", "iiurlwidth": LEBAR})
    halaman = json.loads(get(f"{COMMONS}?{q}"))["query"]["pages"]
    ii = next(iter(halaman.values())).get("imageinfo")
    if not ii:
        return None
    ii, meta = ii[0], ii[0].get("extmetadata", {})
    lisensi = bersihkan(meta.get("LicenseShortName", {}).get("value", ""))
    if not LISENSI_OK.match(lisensi):
        return None
    return {"thumb": ii.get("thumburl") or ii["url"], "halaman": ii.get("descriptionurl", ""),
            "penulis": bersihkan(meta.get("Artist", {}).get("value", ""), 80) or "Tidak diketahui",
            "lisensi": lisensi, "berkas": berkas}


def cari_foto(judul_wiki: str, get=_get) -> dict | None:
    data = json.loads(get(WIKI + urllib.parse.quote(judul_wiki.replace(" ", "_"))))
    if data.get("type") == "disambiguation":
        return None
    src = (data.get("originalimage") or data.get("thumbnail") or {}).get("source")
    berkas = nama_berkas(src) if src else None
    return info_berkas(berkas, get) if berkas else None


def jalankan(config: Path, data: Path, get=_get, waktu: datetime | None = None) -> dict:
    waktu = waktu or datetime.now(timezone.utc)
    tokoh = json.loads((config / "tokoh.json").read_text(encoding="utf-8"))["tokoh"]
    folder = data / "foto"
    folder.mkdir(parents=True, exist_ok=True)
    meta_path = folder / "foto.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    hasil = {"baru": [], "tanpa_foto": [], "galat": []}
    for t in tokoh:
        slug, m = t["slug"], meta.get(t["slug"], {})
        if t.get("foto") is False:
            continue
        if m.get("berkas") and (folder / f"{slug}.jpg").exists():
            continue
        if m.get("dicoba") and m["dicoba"] > (waktu - timedelta(days=COBA_LAGI_HARI)).isoformat():
            continue
        try:
            info = cari_foto(t.get("wikipedia") or t["nama"], get)
            if info:
                (folder / f"{slug}.jpg").write_bytes(get(info.pop("thumb")))
                meta[slug] = info
                hasil["baru"].append(slug)
            else:
                meta[slug] = {"dicoba": waktu.isoformat()}
                hasil["tanpa_foto"].append(slug)
        except Exception as e:
            meta[slug] = {"dicoba": waktu.isoformat()}
            hasil["galat"].append(f"{slug}: {type(e).__name__}: {e}"[:160])
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return hasil
