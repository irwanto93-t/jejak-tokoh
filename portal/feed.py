"""Mengambil dan membaca RSS/Atom tanpa dependensi eksternal."""
from __future__ import annotations

import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

UA = "PortalTokohBot/0.1 (agregator judul berita; menautkan ke artikel asli)"
MAKS_UKURAN = 5 * 1024 * 1024
ATOM = "{http://www.w3.org/2005/Atom}"
TAG_HTML = re.compile(r"<[^>]+>")
SPASI = re.compile(r"\s+")


def ambil_url(url: str, timeout: int = 20) -> bytes:
    """Unduh isi feed. Mendukung path lokal (untuk uji coba)."""
    if not url.startswith(("http://", "https://")):
        return Path(url).read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAKS_UKURAN + 1)
    if len(data) > MAKS_UKURAN:
        raise ValueError("feed terlalu besar")
    return data


def bersihkan(teks: str | None, maks: int | None = None) -> str:
    if not teks:
        return ""
    t = html.unescape(TAG_HTML.sub(" ", teks))
    t = SPASI.sub(" ", t).strip()
    if maks and len(t) > maks:
        t = t[:maks].rsplit(" ", 1)[0] + "…"
    return t


def _tanggal(teks: str | None) -> str | None:
    if not teks:
        return None
    teks = teks.strip()
    dt = None
    try:
        dt = parsedate_to_datetime(teks)
    except (TypeError, ValueError, IndexError):
        try:
            dt = datetime.fromisoformat(teks.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone(timedelta(hours=7)))  # anggap WIB
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _parse_xml(data: bytes) -> ET.Element:
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        # Feed yang kurang rapi: '&' telanjang. Perbaiki lalu coba lagi.
        teks = data.decode("utf-8", errors="replace")
        teks = re.sub(r"&(?!#?\w+;)", "&amp;", teks)
        teks = re.sub(r"^<\?xml[^>]*\?>", "", teks.lstrip())
        return ET.fromstring(teks)


def _teks(el: ET.Element | None) -> str:
    return (el.text or "") if el is not None else ""


def parse_feed(data: bytes) -> list[dict]:
    """Kembalikan daftar item: judul, link, ringkasan, terbit (ISO UTC atau None)."""
    root = _parse_xml(data)
    hasil = []
    for it in root.iter("item"):  # RSS 2.0
        link = _teks(it.find("link")).strip() or _teks(it.find("guid")).strip()
        ringkas = _teks(it.find("description")) or _teks(it.find("{http://purl.org/rss/1.0/modules/content/}encoded"))
        tgl = _teks(it.find("pubDate")) or _teks(it.find("{http://purl.org/dc/elements/1.1/}date"))
        hasil.append({"judul": bersihkan(_teks(it.find("title"))), "link": link,
                      "ringkasan": bersihkan(ringkas, 280), "terbit": _tanggal(tgl)})
    for it in root.iter(f"{ATOM}entry"):  # Atom
        link = ""
        for l in it.findall(f"{ATOM}link"):
            if l.get("rel", "alternate") == "alternate":
                link = l.get("href", "")
                break
        ringkas = _teks(it.find(f"{ATOM}summary")) or _teks(it.find(f"{ATOM}content"))
        tgl = _teks(it.find(f"{ATOM}published")) or _teks(it.find(f"{ATOM}updated"))
        hasil.append({"judul": bersihkan(_teks(it.find(f"{ATOM}title"))), "link": link.strip(),
                      "ringkasan": bersihkan(ringkas, 280), "terbit": _tanggal(tgl)})
    return [h for h in hasil if h["judul"] and h["link"].startswith(("http://", "https://"))]
