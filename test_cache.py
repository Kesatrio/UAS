"""Uji fungsional simulator cache. Jalankan: python test_cache.py"""
import unittest

from cache_sim import Cache, MissClassifier, run_trace
import workloads as W


class TestCache(unittest.TestCase):
    def test_01_pemecahan_alamat_dm(self):
        # DM 1 KB, blok 16 B: offset 4 bit, index 6 bit, tag 6 bit
        c = Cache(1024, 16, ways=1)
        self.assertEqual((c.offset_bits, c.index_bits, c.tag_bits), (4, 6, 6))
        # 0xABCD = 1010 1011 1100 1101 -> tag 101010, index 111100, offset 1101
        tag, idx, off = c.split(0xABCD)
        self.assertEqual((tag, idx, off), (0b101010, 0b111100, 0b1101))

    def test_02_pemecahan_alamat_2way(self):
        c = Cache(1024, 16, ways=2)
        self.assertEqual((c.offset_bits, c.index_bits, c.tag_bits), (4, 5, 7))
        tag, idx, off = c.split(0xABCD)
        self.assertEqual((tag, idx, off), (0b1010101, 0b11100, 0b1101))

    def test_03_miss_pertama_lalu_hit_blok_sama(self):
        c = Cache(1024, 16, 1)
        self.assertFalse(c.access(0x0000))   # compulsory miss
        self.assertTrue(c.access(0x0004))    # blok sama (offset berbeda) -> hit
        self.assertTrue(c.access(0x000F))    # batas akhir blok -> hit
        self.assertFalse(c.access(0x0010))   # batas awal blok berikutnya -> miss

    def test_04_konflik_dm_pingpong(self):
        c = Cache(1024, 16, 1)
        # 0x0000 dan 0x0400 memiliki index sama (selisih = ukuran cache)
        results = [c.access(a) for a in [0x0000, 0x0400, 0x0000, 0x0400]]
        self.assertEqual(results, [False, False, False, False])

    def test_05_2way_menyerap_konflik(self):
        c = Cache(1024, 16, 2)
        results = [c.access(a) for a in [0x0000, 0x0400, 0x0000, 0x0400]]
        self.assertEqual(results, [False, False, True, True])

    def test_06_lru_mengusir_yang_paling_lama(self):
        c = Cache(1024, 16, 2)
        # tiga blok pada set yang sama: A=0x0000, B=0x0200, C=0x0400 (selisih 512 B = jumlah set*blok)
        A, B, Cc = 0x0000, 0x0200, 0x0400
        c.access(A); c.access(B)
        c.access(A)             # A menjadi MRU, B menjadi LRU
        c.access(Cc)            # mengusir B
        self.assertTrue(c.access(A))    # A masih ada
        self.assertFalse(c.access(B))   # B sudah diusir

    def test_07_kasus_batas_alamat_minimum_dan_maksimum(self):
        c = Cache(1024, 16, 2)
        self.assertFalse(c.access(0x0000))
        self.assertFalse(c.access(0xFFFF))
        self.assertTrue(c.access(0xFFFF))
        with self.assertRaises(AssertionError):
            c.access(0x10000)   # di luar 16 bit
        with self.assertRaises(AssertionError):
            c.access(-1)

    def test_08_trace_kosong(self):
        c = Cache(1024, 16, 1)
        r = run_trace(c, [])
        self.assertEqual((r["accesses"], r["hits"], r["misses"]), (0, 0, 0))

    def test_09_klasifikasi_menjumlah_ke_total_miss(self):
        for ways in (1, 2):
            for name, trace in {
                "seq": W.sequential(), "rand": W.random_access(), "loop": W.conflict_loop()
            }.items():
                c = Cache(1024, 16, ways)
                r = run_trace(c, trace)
                self.assertEqual(r["miss_compulsory"] + r["miss_capacity"] + r["miss_conflict"], r["misses"], name)

    def test_10_klasifikasi_konflik_murni(self):
        # pola konflik murni: 2 blok bergantian, total blok jauh < kapasitas -> miss lanjutan = conflict
        c = Cache(1024, 16, 1)
        r = run_trace(c, [0x0000, 0x0400] * 10)
        self.assertEqual(r["miss_compulsory"], 2)
        self.assertEqual(r["miss_conflict"], 18)
        self.assertEqual(r["miss_capacity"], 0)

    def test_11_klasifikasi_kapasitas_murni(self):
        # menyapu 2 KB (128 blok) dua kali pada cache 64 blok: pass ke-2 semua capacity miss
        trace = list(range(0, 2048, 16)) * 2
        c = Cache(1024, 16, 2)
        r = run_trace(c, trace)
        self.assertEqual(r["miss_compulsory"], 128)
        self.assertEqual(r["miss_capacity"], 128)
        self.assertEqual(r["miss_conflict"], 0)

    def test_12_biaya_relatif(self):
        dm = Cache(1024, 16, 1).cost()
        tw = Cache(1024, 16, 2).cost()
        self.assertEqual(dm["total_bits"], 64 * (1 + 6 + 128))          # 8640
        self.assertEqual(tw["total_bits"], 64 * (1 + 7 + 128) + 32)     # 8736
        self.assertEqual((dm["tag_comparators"], tw["tag_comparators"]), (1, 2))

    def test_13_reproduktibel(self):
        a = W.random_access(seed=2026)
        b = W.random_access(seed=2026)
        self.assertEqual(a, b)

    def test_14_ukuran_tidak_valid(self):
        with self.assertRaises(AssertionError):
            Cache(1000, 16, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
