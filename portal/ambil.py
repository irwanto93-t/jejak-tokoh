"""Mengambil semua sumber, mencocokkan tokoh, dan memperbarui data/artikel.json."""
from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .cocok import Pencocok
from .feed import ambil_url, parse_feed

SIMPAN_HARI = 120  # cukup untuk masa uji 3 bulan


def sekarang() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def link_kanonik(url: str) -> str:
    p = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))]
    return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/") or "/", urlencode(q), ""))


def id_artikel(link: str) -> str:
    return hashlib.sha1(link.encode()).hexdigest()[:12]


def muat_json(path: Path, bawaan):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return bawaan


def _ambil_satu(sumber: dict, url: str):
    galat = None
    for timeout in (20, 45):  # satu kali coba ulang untuk timeout/gangguan sesaat
        try:
            return sumber, url, parse_feed(ambil_url(url, timeout)), None
        except Exception as e:  # satu sumber gagal tidak boleh menghentikan yang lain
            galat = f"{type(e).__name__}: {e}"[:200]
    return sumber, url, [], galat


def jalankan(config: Path, data: Path, waktu: datetime | None = None) -> dict:
    waktu = waktu or sekarang()
    tokoh = muat_json(config / "tokoh.json", {})["tokoh"]
    sumber = [s for s in muat_json(config / "sumber.json", {})["sumber"] if s.get("aktif")]
    pencocok = Pencocok(tokoh)

    arsip_path = data / "artikel.json"
    arsip = {a["id"]: a for a in muat_json(arsip_path, [])}
    tugas = [(s, u) for s in sumber for u in s["rss"]]
    lama = muat_json(data / "status.json", {})
    status = {u: lama.get(u, {}) for _, u in tugas}  # buang status sumber yang sudah dihapus/nonaktif
    baru = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for s, url, items, galat in ex.map(lambda t: _ambil_satu(*t), tugas):
            st = status[url]
            st["sumber"] = s["id"]
            st["terakhir_cek"] = waktu.isoformat()
            st["galat"] = galat
            st["jumlah_item"] = len(items)
            if not galat:
                st["terakhir_ok"] = waktu.isoformat()
            for it in items:
                link = link_kanonik(it["link"])
                aid = id_artikel(link)
                cocok = pencocok.cocokkan(it["judul"], it["ringkasan"])
                if aid in arsip:
                    # Perbarui tokoh bila daftar alias berubah.
                    if cocok:
                        arsip[aid]["tokoh"] = cocok
                    continue
                if not cocok:
                    continue
                terbit = it["terbit"] or waktu.isoformat()
                # Tanggal di masa depan (zona waktu salah di feed) dipangkas ke waktu ambil.
                if terbit > waktu.isoformat():
                    terbit = waktu.isoformat()
                arsip[aid] = {"id": aid, "judul": it["judul"], "link": link, "ringkasan": it["ringkasan"],
                              "sumber": s["id"], "terbit": terbit, "diambil": waktu.isoformat(), "tokoh": cocok}
                baru += 1

    batas = (waktu - timedelta(days=SIMPAN_HARI)).isoformat()
    daftar = sorted((a for a in arsip.values() if a["terbit"] >= batas), key=lambda a: a["terbit"], reverse=True)

    data.mkdir(parents=True, exist_ok=True)
    arsip_path.write_text(json.dumps(daftar, ensure_ascii=False, indent=0), encoding="utf-8")
    (data / "status.json").write_text(json.dumps(status, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    gagal = [u for u, st in status.items() if st.get("galat")]
    return {"baru": baru, "total": len(daftar), "feed": len(tugas), "feed_gagal": gagal}
