"""Uji logika sesi simulasi interaktif. Jalankan: python test_sesi.py"""
import csv
import os
import unittest

from sesi_simulasi import Sesi, ParameterError, parse_alamat, parse_banyak

HERE = os.path.dirname(os.path.abspath(__file__))


def hasil_final():
    with open(os.path.join(HERE, "results", "hasil_final.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


class TestSesi(unittest.TestCase):
    def test_01_sama_dengan_eksperimen_pada_tiga_workload(self):
        """Hit, miss, dan 3C dari sesi interaktif harus sama dengan results/hasil_final.csv."""
        ref = hasil_final()
        for w in ("sekuensial", "acak", "loop_konflik"):
            s = Sesi()
            s.muat_beban(w)
            s.jalankan_semua()
            st = s.statistik()
            for kunci, nama in (("dm", "baseline_DM"), ("tw", "usulan_2way_LRU")):
                r = next(x for x in ref if x["workload"] == w and x["desain"] == nama)
                self.assertEqual(st[kunci]["akses"], int(r["accesses"]), (w, nama))
                self.assertEqual(st[kunci]["hit"], int(r["hits"]), (w, nama))
                self.assertEqual(st[kunci]["miss"], int(r["misses"]), (w, nama))
                self.assertEqual(st[kunci]["miss_compulsory"], int(r["miss_compulsory"]), (w, nama))
                self.assertEqual(st[kunci]["miss_capacity"], int(r["miss_capacity"]), (w, nama))
                self.assertEqual(st[kunci]["miss_conflict"], int(r["miss_conflict"]), (w, nama))
                self.assertAlmostEqual(st[kunci]["amat"], float(r["AMAT_relatif"]), places=3)

    def test_02_akses_manual_konflik(self):
        s = Sesi()
        rec = [s.akses_manual(a) for a in (0x0000, 0x0400, 0x0000, 0x0400)]
        self.assertEqual([r["dm"]["label"] for r in rec], ["compulsory", "compulsory", "conflict", "conflict"])
        self.assertEqual([r["tw"]["label"] for r in rec], ["compulsory", "compulsory", "hit", "hit"])
        self.assertEqual([r["dm"]["hit"] for r in rec], [False] * 4)

    def test_03_pemecahan_alamat_pada_catatan(self):
        s = Sesi()
        r = s.akses_manual(0xABCD)
        self.assertEqual((r["dm"]["tag"], r["dm"]["index"], r["dm"]["offset"]), (0b101010, 0b111100, 0b1101))
        self.assertEqual((r["tw"]["tag"], r["tw"]["index"], r["tw"]["offset"]), (0b1010101, 0b11100, 0b1101))

    def test_04_blok_terusir_dicatat(self):
        s = Sesi()
        s.akses_manual(0x0000)
        r = s.akses_manual(0x0400)           # DM: set 0 penuh, blok 0x0000 (tag 0) diusir
        self.assertEqual(r["dm"]["terusir"], 0)
        self.assertIsNone(r["tw"]["terusir"])  # 2-way: masih ada tempat

    def test_05_mundur_memulihkan_keadaan(self):
        s = Sesi()
        s.muat_beban("acak")
        for _ in range(50):
            s.langkah()
        st50 = s.statistik()
        s.langkah()
        self.assertTrue(s.mundur())
        self.assertEqual(s.statistik(), st50)
        self.assertEqual(s.pos, 50)
        # mundur sampai awal
        while s.mundur():
            pass
        self.assertEqual((s.pos, s.statistik()["dm"]["akses"]), (0, 0))
        self.assertFalse(s.mundur())

    def test_06_reset_menyimpan_jejak(self):
        s = Sesi()
        s.muat_beban("loop_konflik")
        s.jalankan_semua()
        n = len(s.trace)
        s.reset()
        self.assertEqual((s.pos, len(s.trace), s.statistik()["dm"]["akses"]), (0, n, 0))
        self.assertTrue(s.langkah() is not None)

    def test_07_akses_manual_memotong_sisa_jejak(self):
        s = Sesi()
        s.muat_beban("sekuensial")
        s.langkah(); s.langkah()
        s.akses_manual(0x0100)
        self.assertEqual((s.pos, len(s.trace)), (3, 3))
        self.assertIsNone(s.langkah())

    def test_08_validasi_parameter(self):
        with self.assertRaises(ParameterError):
            Sesi(size=1000)                 # bukan pangkat dua
        with self.assertRaises(ParameterError):
            Sesi(block=12)
        with self.assertRaises(ParameterError):
            Sesi(size=1024, block=1024)     # kurang dari dua blok
        with self.assertRaises(ParameterError):
            Sesi(size=1 << 16, block=4)     # terlalu banyak blok
        with self.assertRaises(ParameterError):
            Sesi(addr_bits=10)              # ruang alamat tidak lebih besar dari cache
        with self.assertRaises(ParameterError):
            Sesi(hit_time=0)
        with self.assertRaises(ParameterError):
            Sesi(miss_penalty=-1)

    def test_09_alamat_di_luar_rentang(self):
        s = Sesi()
        with self.assertRaises(ParameterError):
            s.akses_manual(0x10000)
        with self.assertRaises(ParameterError):
            s.akses_manual(-1)
        self.assertIsNotNone(s.akses_manual(0xFFFF))

    def test_10_beban_terlalu_besar_untuk_lebar_alamat(self):
        s = Sesi(addr_bits=11)              # 2 KB ruang alamat; sekuensial butuh 8 KB
        with self.assertRaises(ParameterError):
            s.muat_beban("sekuensial")

    def test_11_parse_alamat(self):
        self.assertEqual(parse_alamat("0xABCD"), 0xABCD)
        self.assertEqual(parse_alamat("0b101"), 5)
        self.assertEqual(parse_alamat(" 43981 "), 43981)
        self.assertEqual(parse_banyak("0x0000, 0x0400;1024 0b11"), [0, 0x400, 1024, 3])
        for buruk in ("", "abc", "0xZZ", "12.5"):
            with self.assertRaises(ParameterError):
                parse_alamat(buruk)
        with self.assertRaises(ParameterError):
            parse_banyak("  , ")

    def test_12_parameter_lain_tetap_konsisten(self):
        s = Sesi(size=2048, block=32, addr_bits=16)
        s.muat_beban("loop_konflik")
        s.jalankan_semua()
        st = s.statistik()
        self.assertEqual(st["dm"]["hit"], 0)            # stride = ukuran cache -> selalu konflik
        self.assertEqual(st["tw"]["miss_conflict"], 0)
        self.assertEqual(s.biaya()["tw"]["tag_comparators"], 2)

    def test_13_faktor_waktu_hit_memengaruhi_amat(self):
        a = Sesi(faktor_2way=1.0); b = Sesi(faktor_2way=1.5)
        for s in (a, b):
            s.muat_beban("acak"); s.jalankan_semua()
        self.assertGreater(b.statistik()["tw"]["amat"], a.statistik()["tw"]["amat"])
        self.assertEqual(a.statistik()["dm"]["amat"], b.statistik()["dm"]["amat"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
