"""Logika sesi simulasi interaktif (tanpa pustaka grafis, sehingga dapat diuji sendiri).

Satu sesi menjalankan dua cache dengan jejak alamat yang sama:
  - direct-mapped (1 way)
  - 2-way set-associative dengan penggantian LRU
dan mencatat hasil tiap akses (tag, index, offset, hit atau miss, label 3C).

Memakai Cache dan MissClassifier dari cache_sim.py, jadi hasilnya identik dengan run_experiments.py
bila parameter dan workload sama.
"""
from cache_sim import Cache, MissClassifier, amat
import workloads as W


class ParameterError(ValueError):
    """Masukan pengguna tidak valid (pesannya aman ditampilkan apa adanya)."""


def _pangkat2(x):
    return x > 0 and (x & (x - 1)) == 0


def parse_alamat(teks):
    """Ubah teks menjadi bilangan bulat. Format: 0x1F (hex), 0b101 (biner), atau desimal."""
    t = teks.strip().lower().replace("_", "")
    if not t:
        raise ParameterError("Alamat kosong.")
    try:
        if t.startswith("0x"):
            return int(t, 16)
        if t.startswith("0b"):
            return int(t, 2)
        return int(t, 10)
    except ValueError:
        raise ParameterError(f'Alamat tidak valid: "{teks.strip()}". Pakai 0x... (hex), 0b... (biner), atau desimal.')


def parse_banyak(teks):
    """Pisahkan beberapa alamat yang dipisah koma, titik koma, atau spasi."""
    bagian = [p for p in teks.replace(";", ",").replace(" ", ",").split(",") if p.strip()]
    if not bagian:
        raise ParameterError("Alamat kosong.")
    return [parse_alamat(p) for p in bagian]


class Sesi:
    MAKS_BLOK = 256  # batas agar tampilan set tetap terbaca

    NAMA_BEBAN = {"sekuensial": "Sekuensial", "acak": "Acak", "loop_konflik": "Loop konflik"}

    def __init__(self, size=1024, block=16, addr_bits=16, hit_time=1.0, miss_penalty=10.0, faktor_2way=1.0, seed=2026):
        self.seed = seed
        self.terapkan(size, block, addr_bits, hit_time, miss_penalty, faktor_2way)

    # ---------- parameter ----------
    def terapkan(self, size, block, addr_bits, hit_time, miss_penalty, faktor_2way):
        if not _pangkat2(size):
            raise ParameterError("Ukuran cache harus pangkat dua (misalnya 512, 1024, 2048).")
        if not _pangkat2(block) or block < 4:
            raise ParameterError("Ukuran blok harus pangkat dua dan minimal 4 B.")
        if size < 2 * block:
            raise ParameterError("Ukuran cache minimal dua kali ukuran blok (agar 2-way punya satu set).")
        if size // block > self.MAKS_BLOK:
            raise ParameterError(f"Maksimal {self.MAKS_BLOK} blok (ukuran cache / ukuran blok) agar tampilan terbaca.")
        if not 8 <= addr_bits <= 32:
            raise ParameterError("Lebar alamat harus 8 sampai 32 bit.")
        if (1 << addr_bits) <= size:
            raise ParameterError("Ruang alamat harus lebih besar dari ukuran cache (tambah bit alamat).")
        if hit_time <= 0:
            raise ParameterError("Waktu hit harus lebih besar dari 0.")
        if miss_penalty < 0:
            raise ParameterError("Miss penalty tidak boleh negatif.")
        if faktor_2way <= 0:
            raise ParameterError("Faktor waktu hit 2-way harus lebih besar dari 0.")
        self.size, self.block, self.addr_bits = size, block, addr_bits
        self.hit_time, self.miss_penalty, self.faktor = hit_time, miss_penalty, faktor_2way
        self.trace = []
        self.nama_beban = "manual"
        self._bangun()

    def _bangun(self):
        """Kosongkan kedua cache dan statistik, kembali ke akses ke-0 (jejak tidak dihapus)."""
        self.dm = Cache(self.size, self.block, 1, self.addr_bits)
        self.tw = Cache(self.size, self.block, 2, self.addr_bits)
        self.clf_dm = MissClassifier(self.dm)
        self.clf_tw = MissClassifier(self.tw)
        self.pos = 0
        self.riwayat = []

    # ---------- beban kerja ----------
    def muat_beban(self, nama):
        """Muat workload. Ukuran diskalakan terhadap cache (pada default 1 KB sama persis dengan eksperimen).

        sekuensial   : array 8 x ukuran cache, dua putaran
        acak         : 4096 akses acak pada region 2 x ukuran cache, seed tetap
        loop_konflik : a[i] dan b[i] bergantian, b = a + ukuran cache, 64 elemen, 20 iterasi
        """
        if nama == "sekuensial":
            tr = W.sequential(total_bytes=8 * self.size, passes=2)
        elif nama == "acak":
            tr = W.random_access(region_bytes=2 * self.size, n=4096, seed=self.seed)
        elif nama == "loop_konflik":
            tr = W.conflict_loop(words=64, iterations=20, stride=self.size)
        else:
            raise ParameterError(f"Beban kerja tidak dikenal: {nama}")
        if max(tr) >= (1 << self.addr_bits):
            raise ParameterError(f"Beban '{self.NAMA_BEBAN[nama]}' butuh alamat sampai {max(tr)}; tambah lebar alamat.")
        self.trace = tr
        self.nama_beban = nama
        self._bangun()
        return len(tr)

    # ---------- eksekusi ----------
    def _proses(self, addr):
        rec = {"no": len(self.riwayat) + 1, "addr": addr}
        for kunci, c, clf in (("dm", self.dm, self.clf_dm), ("tw", self.tw, self.clf_tw)):
            tag, idx, off = c.split(addr)
            s = c.sets[idx]
            terusir = next(iter(s)) if len(s) >= c.ways else None  # blok LRU bila set penuh
            hit = clf.access(addr)
            rec[kunci] = {"tag": tag, "index": idx, "offset": off, "hit": hit,
                          "label": "hit" if hit else clf.last_label, "terusir": None if hit else terusir}
        self.riwayat.append(rec)
        return rec

    def selesai(self):
        return self.pos >= len(self.trace)

    def langkah(self):
        """Proses satu akses berikutnya. Kembalikan catatan akses, atau None bila jejak habis."""
        if self.selesai():
            return None
        rec = self._proses(self.trace[self.pos])
        self.pos += 1
        return rec

    def jalankan_semua(self):
        while self.langkah() is not None:
            pass

    def mundur(self):
        """Mundur satu akses dengan mengulang jejak dari awal sampai akses sebelumnya."""
        if self.pos == 0:
            return False
        target = self.pos - 1
        self._bangun()
        for a in self.trace[:target]:
            self._proses(a)
        self.pos = target
        return True

    def reset(self):
        self._bangun()

    def akses_manual(self, addr):
        """Tambahkan satu alamat ketikan pengguna pada posisi sekarang lalu proses."""
        if not 0 <= addr < (1 << self.addr_bits):
            raise ParameterError(f"Alamat {addr} di luar ruang alamat {self.addr_bits} bit (0 sampai {(1 << self.addr_bits) - 1}).")
        del self.trace[self.pos:]
        self.trace.append(addr)
        if self.nama_beban != "manual" and self.pos == 0:
            self.nama_beban = "manual"
        return self.langkah()

    # ---------- keluaran ----------
    def statistik(self):
        out = {}
        for kunci, c, clf, f in (("dm", self.dm, self.clf_dm, 1.0), ("tw", self.tw, self.clf_tw, self.faktor)):
            n = c.accesses
            hr = c.hits / n if n else 0.0
            d = {"akses": n, "hit": c.hits, "miss": c.misses, "hit_rate": hr,
                 "amat": amat(hr, self.hit_time * f, self.miss_penalty) if n else None}
            d.update({f"miss_{k}": v for k, v in clf.counts.items()})
            out[kunci] = d
        return out

    def biaya(self):
        return {"dm": self.dm.cost(), "tw": self.tw.cost()}
