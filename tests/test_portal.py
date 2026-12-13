import json
import urllib.parse
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from portal import ambil, bangun
from portal.cocok import Pencocok
from portal.feed import parse_feed

AKAR = Path(__file__).resolve().parent.parent
FIX = AKAR / "tests" / "fixtures"
WAKTU = datetime(2026, 12, 13, 3, 0, tzinfo=timezone.utc)


class TesCocok(unittest.TestCase):
    def setUp(self):
        self.p = Pencocok(json.loads((FIX / "config" / "tokoh.json").read_text())["tokoh"])

    def test_kata_utuh(self):
        self.assertEqual(self.p.cocokkan("Budi Santoso hadir"), ["budi-santoso"])
        self.assertEqual(self.p.cocokkan("Klub Budiman FC juara"), [])

    def test_peka_huruf(self):
        self.assertEqual(self.p.cocokkan("sari buah segar"), [])

    def test_kecuali(self):
        self.assertEqual(self.p.cocokkan("Jalan Sari Rejo ditutup"), [])
        self.assertEqual(self.p.cocokkan("Jalan Sari Rejo ditutup, kata Sari"), ["sari-wulandari"])

    def test_banyak_tokoh(self):
        self.assertEqual(self.p.cocokkan("Sari dan Budi rapat"), ["budi-santoso", "sari-wulandari"])


class TesFeed(unittest.TestCase):
    def test_rss(self):
        it = parse_feed((FIX / "rss.xml").read_bytes())
        self.assertEqual(len(it), 5)
        self.assertEqual(it[0]["ringkasan"], "Gubernur Budi meresmikan jembatan & jalan baru.")
        self.assertEqual(it[0]["terbit"], "2026-12-11T02:00:00+00:00")

    def test_atom(self):
        it = parse_feed((FIX / "atom.xml").read_bytes())
        self.assertEqual(it[0]["link"], "https://atom.test/w/1")

    def test_xml_rusak(self):
        self.assertEqual(parse_feed((FIX / "rusak.xml").read_bytes())[0]["judul"], "Budi & Sari Bertemu")


class TesAlur(unittest.TestCase):
    def test_ambil_lalu_bangun(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            import os
            cwd = os.getcwd()
            os.chdir(AKAR)
            try:
                h = ambil.jalankan(FIX / "config", d / "data", WAKTU)
                h2 = ambil.jalankan(FIX / "config", d / "data", WAKTU)  # idempoten
            finally:
                os.chdir(cwd)
            self.assertEqual(h["baru"], 4)
            self.assertEqual(h2["baru"], 0)
            self.assertEqual(len(h["feed_gagal"]), 1)
            data = json.loads((d / "data" / "artikel.json").read_text())
            self.assertNotIn("utm_source", json.dumps(data))
            self.assertTrue(all(a["tokoh"] for a in data))

            bangun.Situs(FIX / "config", d / "data", d / "public", AKAR / "static", WAKTU).tulis()
            html = (d / "public" / "tokoh" / "budi-santoso.html").read_text()
            self.assertIn("Budi Santoso Resmikan Jembatan", html)
            self.assertIn('rel="noopener nofollow"', html)
            self.assertIn("Bermasalah", (d / "public" / "metodologi.html").read_text())


if __name__ == "__main__":
    unittest.main()


class TesFoto(unittest.TestCase):
    def palsu(self, lisensi):
        def get(url):
            if "rest_v1/page/summary/Budi_Santoso" in url:
                return json.dumps({"type": "standard", "originalimage": {"source": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Budi_2024.jpg"}}).encode()
            if "rest_v1/page/summary/" in url:
                return json.dumps({"type": "disambiguation"}).encode()
            if "commons.wikimedia.org/w/api.php" in url:
                self.assertIn("File%3ABudi_2024.jpg", url)
                return json.dumps({"query": {"pages": {"1": {"imageinfo": [{"url": "u", "thumburl": "https://upload.wikimedia.org/thumb.jpg",
                    "descriptionurl": "https://commons.wikimedia.org/wiki/File:Budi_2024.jpg",
                    "extmetadata": {"LicenseShortName": {"value": lisensi}, "Artist": {"value": "<a href='x'>Fotografer A</a>"}}}]}}}}).encode()
            if url == "https://upload.wikimedia.org/thumb.jpg":
                return b"\xff\xd8JPEGDATA"
            raise AssertionError(url)
        return get

    def test_nama_berkas(self):
        from portal.foto import nama_berkas
        self.assertEqual(nama_berkas("https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Foo_%28x%29.jpg/240px-Foo.jpg"), "Foo_(x).jpg")
        self.assertIsNone(nama_berkas("https://upload.wikimedia.org/wikipedia/id/a/ab/NonFree.jpg"))

    def test_lisensi_bebas_dipakai_dan_dibangun(self):
        from portal import foto
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            h = foto.jalankan(FIX / "config", d / "data", self.palsu("CC BY-SA 4.0"), WAKTU)
            self.assertEqual(h["baru"], ["budi-santoso"])
            self.assertEqual([x.split(":")[0] for x in h["tanpa_foto"]], ["sari-wulandari"])
            meta = json.loads((d / "data" / "foto" / "foto.json").read_text())
            self.assertEqual(meta["budi-santoso"]["penulis"], "Fotografer A")
            # Jalan kedua tidak mengunduh ulang dan tidak mencoba lagi sebelum 7 hari.
            h2 = foto.jalankan(FIX / "config", d / "data", lambda u: self.fail(u), WAKTU)
            self.assertEqual(h2["baru"], [])
            bangun.Situs(FIX / "config", d / "data", d / "public", AKAR / "static", WAKTU).tulis()
            self.assertTrue((d / "public" / "foto" / "budi-santoso.jpg").exists())
            self.assertIn('../foto/budi-santoso.jpg', (d / "public" / "tokoh" / "budi-santoso.html").read_text())
            self.assertIn("CC BY-SA 4.0", (d / "public" / "tokoh" / "budi-santoso.html").read_text())

    def test_lisensi_tidak_bebas_ditolak(self):
        from portal import foto
        with tempfile.TemporaryDirectory() as d:
            h = foto.jalankan(FIX / "config", Path(d), self.palsu("Fair use"), WAKTU)
            self.assertEqual(h["baru"], [])


class TesFotoWikidata(unittest.TestCase):
    def test_cadangan_wikidata(self):
        from portal.foto import cari_foto

        def get(url):
            if "rest_v1/page/summary/" in url:
                return json.dumps({"type": "standard", "wikibase_item": "Q1",
                                   "originalimage": {"source": "https://upload.wikimedia.org/wikipedia/id/a/ab/Lokal.jpg"}}).encode()
            if "wikidata.org" in url:
                return json.dumps({"entities": {"Q1": {"claims": {"P18": [{"mainsnak": {"datavalue": {"value": "Potret Resmi.jpg"}}}]}}}}).encode()
            if "commons.wikimedia.org/w/api.php" in url:
                self.assertIn("Potret_Resmi.jpg", urllib.parse.unquote(url))
                return json.dumps({"query": {"pages": {"1": {"imageinfo": [{"url": "u", "descriptionurl": "d",
                    "extmetadata": {"LicenseShortName": {"value": "Public domain"}}}]}}}}).encode()
            raise AssertionError(url)

        self.assertEqual(cari_foto("Tokoh", get)["berkas"], "Potret_Resmi.jpg")
