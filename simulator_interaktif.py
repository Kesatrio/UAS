"""Simulator cache interaktif (kalkulator cache): direct-mapped vs 2-way LRU berdampingan.

Jalankan:   python simulator_interaktif.py
Butuh:      pip install pygame

Cara pakai singkat:
  1. Ubah parameter di baris atas lalu tekan "Terapkan" (opsional, bawaan 1 KB / blok 16 B / alamat 16 bit).
  2. Ketik alamat (0x0000, 0b1010, atau desimal; boleh beberapa dipisah koma) lalu tekan "Akses" atau Enter,
     atau pilih beban kerja (Sekuensial, Acak, Loop konflik) lalu tekan Langkah / Putar / Selesai.
  3. Amati pemecahan alamat, isi tiap set, hit atau miss, label 3C, dan statistik kedua desain.
Pintasan (bila tidak sedang mengetik): Spasi = Langkah, Panah kiri = Mundur, P = Putar/Jeda.

Logika simulasi ada di sesi_simulasi.py (memakai cache_sim.py). File ini hanya tampilan.
"""
import math
import os
import sys

import pygame

from sesi_simulasi import Sesi, ParameterError, parse_banyak

LEBAR, TINGGI = 1280, 800

WARNA = {
    "latar": (247, 247, 249), "panel": (255, 255, 255), "teks": (25, 25, 30), "redup": (105, 105, 115),
    "garis": (70, 70, 80), "garis_muda": (205, 205, 212), "kosong": (234, 234, 238), "isi": (168, 184, 210),
    "tombol": (226, 229, 237), "tombol_aktif": (170, 190, 235), "kotak": (255, 255, 255), "galat": (190, 40, 40),
    "ok": (30, 120, 60),
    "hit": (105, 192, 122), "compulsory": (120, 165, 235), "capacity": (178, 135, 215), "conflict": (232, 110, 98),
    "tag": (190, 212, 242), "index": (250, 217, 160), "offset": (192, 230, 192),
}
KECEPATAN = [("Lambat", 600, 1), ("Sedang", 200, 1), ("Cepat", 40, 6)]
KETERANGAN_LABEL = {
    "hit": "hit: blok sudah ada di cache",
    "compulsory": "compulsory: blok pertama kali diakses",
    "capacity": "capacity: tidak muat, walau fully-associative",
    "conflict": "conflict: terusir hanya karena pemetaan",
}


def f2(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


def ribu(x):
    return f"{int(x):,}".replace(",", ".")


def buat_font(ukuran, tebal=False):
    return pygame.font.SysFont("arial,calibri,liberationsans,dejavusans", ukuran, bold=tebal)


class Kotak:
    """Kotak isian teks satu baris."""

    def __init__(self, rect, nilai, label, boleh, aksi=None):
        self.rect = pygame.Rect(rect)
        self.teks, self.label, self.boleh, self.aksi, self.fokus = nilai, label, boleh, aksi, False

    def event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.fokus = self.rect.collidepoint(e.pos)
            return self.fokus
        if e.type == pygame.KEYDOWN and self.fokus:
            if e.key == pygame.K_BACKSPACE:
                self.teks = self.teks[:-1]
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.aksi:
                    self.aksi()
            elif e.key == pygame.K_ESCAPE:
                self.fokus = False
            elif e.unicode and e.unicode.isprintable() and all(ch in self.boleh for ch in e.unicode):
                self.teks += e.unicode
            return True
        return False


class Tombol:
    def __init__(self, rect, teks, aksi):
        self.rect, self.teks, self.aksi = pygame.Rect(rect), teks, aksi

    def event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.collidepoint(e.pos):
            self.aksi()
            return True
        return False


ANGKA = "0123456789."
ALAMAT = "0123456789abcdefABCDEFxXbB, ;"


class Aplikasi:
    def __init__(self, sesi=None):
        pygame.init()
        pygame.display.set_caption("Simulator Cache: Direct-Mapped vs 2-Way LRU")
        self.layar = pygame.display.set_mode((LEBAR, TINGGI))
        self.f_kecil, self.f_normal = buat_font(13), buat_font(15)
        self.f_tebal, self.f_judul, self.f_besar = buat_font(15, True), buat_font(22, True), buat_font(20, True)
        self.sesi = sesi or Sesi()
        self.putar, self.terakhir, self.idx_cepat = False, 0, 1
        self.pesan = ("Pilih beban kerja atau ketik alamat, lalu tekan Akses.", WARNA["redup"])
        s = self.sesi
        k = lambda x, w, nilai, label, boleh=ANGKA: Kotak((x, 82, w, 28), nilai, label, boleh, self.terapkan)
        self.kotak = {
            "size": k(20, 90, str(s.size), "Cache (B)"), "block": k(125, 70, str(s.block), "Blok (B)"),
            "bits": k(210, 70, str(s.addr_bits), "Alamat (bit)"), "hit": k(295, 70, f"{s.hit_time:g}", "Waktu hit"),
            "pen": k(380, 80, f"{s.miss_penalty:g}", "Miss penalty"), "f": k(475, 100, f"{s.faktor:g}", "Faktor hit 2-way"),
        }
        self.kotak["alamat"] = Kotak((20, 128, 360, 28), "", "Alamat (0x..., 0b..., atau desimal; pisah dengan koma)", ALAMAT, self.akses_manual)
        self.tombol = [
            Tombol((590, 82, 100, 28), "Terapkan", self.terapkan),
            Tombol((730, 82, 120, 28), "Sekuensial", lambda: self.muat("sekuensial")),
            Tombol((855, 82, 80, 28), "Acak", lambda: self.muat("acak")),
            Tombol((940, 82, 120, 28), "Loop konflik", lambda: self.muat("loop_konflik")),
            Tombol((390, 128, 80, 28), "Akses", self.akses_manual),
            Tombol((500, 128, 90, 28), "Langkah", self.langkah),
            Tombol((595, 128, 80, 28), "Mundur", self.mundur),
            Tombol((680, 128, 90, 28), "Putar", self.ganti_putar),
            Tombol((775, 128, 90, 28), "Selesai", self.selesai),
            Tombol((870, 128, 80, 28), "Reset", self.reset),
            Tombol((955, 128, 120, 28), "Lambat", self.ganti_kecepatan),
        ]
        self.tombol_putar, self.tombol_cepat = self.tombol[7], self.tombol[10]
        self.tombol_cepat.teks = KECEPATAN[self.idx_cepat][0]

    # ---------- aksi ----------
    def _info(self, teks):
        self.pesan = (teks, WARNA["ok"])

    def _galat(self, teks):
        self.pesan = (teks, WARNA["galat"])

    def terapkan(self):
        try:
            b = self.kotak
            self.sesi.terapkan(self._int(b["size"]), self._int(b["block"]), self._int(b["bits"]),
                               self._float(b["hit"]), self._float(b["pen"]), self._float(b["f"]))
        except ParameterError as e:
            self._galat(str(e))
            return
        self.putar = False
        self._info("Parameter diterapkan, cache dikosongkan. Pilih beban kerja atau ketik alamat.")

    def _int(self, kotak):
        try:
            return int(kotak.teks)
        except ValueError:
            raise ParameterError(f'"{kotak.label}" harus bilangan bulat.')

    def _float(self, kotak):
        try:
            return float(kotak.teks)
        except ValueError:
            raise ParameterError(f'"{kotak.label}" harus berupa angka.')

    def muat(self, nama):
        try:
            n = self.sesi.muat_beban(nama)
        except ParameterError as e:
            self._galat(str(e))
            return
        self.putar = False
        self._info(f"Beban {Sesi.NAMA_BEBAN[nama]} dimuat ({ribu(n)} akses). Tekan Langkah, Putar, atau Selesai.")

    def akses_manual(self):
        try:
            alamat = parse_banyak(self.kotak["alamat"].teks)
            for a in alamat:
                self.sesi.akses_manual(a)
        except ParameterError as e:
            self._galat(str(e))
            return
        self.putar = False
        self.kotak["alamat"].teks = ""
        self._info(f"{len(alamat)} alamat diproses.")

    def langkah(self):
        self.putar = False
        if self.sesi.langkah() is None:
            self._info("Semua akses sudah diproses. Tekan Reset untuk mengulang.")
        else:
            self.pesan = ("", WARNA["redup"])

    def mundur(self):
        self.putar = False
        if not self.sesi.mundur():
            self._info("Sudah di akses pertama.")
        else:
            self.pesan = ("", WARNA["redup"])

    def selesai(self):
        self.putar = False
        if self.sesi.selesai():
            self._info("Tidak ada akses tersisa.")
            return
        self.sesi.jalankan_semua()
        self._info("Semua akses diproses.")

    def reset(self):
        self.putar = False
        self.sesi.reset()
        self._info("Cache dikosongkan; jejak akses tetap, kembali ke akses pertama.")

    def ganti_putar(self):
        if self.sesi.selesai():
            self._info("Tidak ada akses tersisa. Tekan Reset atau pilih beban kerja.")
            return
        self.putar = not self.putar

    def ganti_kecepatan(self):
        self.idx_cepat = (self.idx_cepat + 1) % len(KECEPATAN)
        self.tombol_cepat.teks = KECEPATAN[self.idx_cepat][0]

    def tick(self, sekarang):
        """Dipanggil tiap frame; menjalankan mode Putar sesuai kecepatan."""
        nama, jeda, jumlah = KECEPATAN[self.idx_cepat]
        if self.putar and sekarang - self.terakhir >= jeda:
            self.terakhir = sekarang
            for _ in range(jumlah):
                if self.sesi.langkah() is None:
                    self.putar = False
                    self._info("Selesai: semua akses diproses.")
                    break

    # ---------- event ----------
    def proses_event(self, e):
        if e.type == pygame.QUIT:
            return False
        for b in self.kotak.values():
            if e.type == pygame.MOUSEBUTTONDOWN:
                b.event(e)
        if e.type == pygame.KEYDOWN:
            if any(b.fokus for b in self.kotak.values()):
                for b in self.kotak.values():
                    b.event(e)
            elif e.key == pygame.K_SPACE:
                self.langkah()
            elif e.key == pygame.K_LEFT:
                self.mundur()
            elif e.key == pygame.K_p:
                self.ganti_putar()
        if e.type == pygame.MOUSEBUTTONDOWN:
            for t in self.tombol:
                if t.event(e):
                    break
        return True

    # ---------- gambar ----------
    def teks(self, s, x, y, font=None, warna=None, tengah=False, kanan=False):
        gbr = (font or self.f_normal).render(s, True, warna or WARNA["teks"])
        r = gbr.get_rect()
        if tengah:
            r.center = (x, y)
        elif kanan:
            r.topright = (x, y)
        else:
            r.topleft = (x, y)
        self.layar.blit(gbr, r)
        return r

    def gambar(self):
        L = self.layar
        L.fill(WARNA["latar"])
        self.teks("Simulator Cache: Direct-Mapped vs 2-Way LRU", 20, 14, self.f_judul)
        self.teks("Parameter bawaan sama dengan laporan: 1 KB, blok 16 B, alamat 16 bit. Waktu dalam siklus relatif (asumsi model).", 20, 44, self.f_kecil, WARNA["redup"])
        for b in self.kotak.values():
            self.teks(b.label, b.rect.x, b.rect.y - 17, self.f_kecil, WARNA["redup"])
            pygame.draw.rect(L, WARNA["kotak"], b.rect, border_radius=4)
            pygame.draw.rect(L, WARNA["garis"] if b.fokus else WARNA["garis_muda"], b.rect, 2 if b.fokus else 1, border_radius=4)
            tampil = b.teks + ("|" if b.fokus else "")
            self.teks(tampil, b.rect.x + 7, b.rect.y + 5, self.f_normal)
        self.teks("Beban kerja", 730, 65, self.f_kecil, WARNA["redup"])
        self.tombol_putar.teks = "Jeda" if self.putar else "Putar"
        for t in self.tombol:
            aktif = t is self.tombol_putar and self.putar
            pygame.draw.rect(L, WARNA["tombol_aktif"] if aktif else WARNA["tombol"], t.rect, border_radius=5)
            pygame.draw.rect(L, WARNA["garis_muda"], t.rect, 1, border_radius=5)
            self.teks(t.teks, t.rect.centerx, t.rect.centery, self.f_normal, tengah=True)
        s = self.sesi
        self.teks(f"Beban: {Sesi.NAMA_BEBAN.get(s.nama_beban, 'manual')}", 1090, 120, self.f_normal)
        self.teks(f"Akses {ribu(s.pos)} dari {ribu(len(s.trace))}", 1090, 142, self.f_normal)
        self.teks(self.pesan[0], 20, 164, self.f_normal, self.pesan[1])
        self.panel(20, 190, 610, 410, "dm", s.dm, f"Direct-mapped: {s.dm.num_sets} set x 1 way")
        self.panel(650, 190, 610, 410, "tw", s.tw, f"2-way LRU: {s.tw.num_sets} set x 2 way")
        self.log(20, 612)
        self.legenda(800, 612)

    def panel(self, x0, y0, w, h, kunci, cache, judul):
        L, s = self.layar, self.sesi
        pygame.draw.rect(L, WARNA["panel"], (x0, y0, w, h), border_radius=8)
        pygame.draw.rect(L, WARNA["garis_muda"], (x0, y0, w, h), 1, border_radius=8)
        self.teks(judul, x0 + 14, y0 + 10, self.f_besar)
        rec = s.riwayat[-1] if s.riwayat else None
        d = rec[kunci] if rec else None
        # lencana hasil
        lb = pygame.Rect(x0 + w - 230, y0 + 8, 216, 30)
        if d:
            pygame.draw.rect(L, WARNA[d["label"]], lb, border_radius=6)
            self.teks("HIT" if d["hit"] else f"MISS: {d['label']}", lb.centerx, lb.centery, self.f_tebal, tengah=True)
        else:
            pygame.draw.rect(L, WARNA["kosong"], lb, border_radius=6)
            self.teks("belum ada akses", lb.centerx, lb.centery, self.f_normal, WARNA["redup"], tengah=True)
        # pemecahan alamat
        bits = s.addr_bits
        self.teks(f"Alamat terakhir: {('0x%X (%d)' % (rec['addr'], rec['addr'])) if rec else '-'}", x0 + 14, y0 + 48, self.f_normal)
        bw = min(32.0, (w - 28) / bits)
        biner = format(rec["addr"], f"0{bits}b") if rec else None
        for i in range(bits):
            medan = "tag" if i < cache.tag_bits else ("index" if i < cache.tag_bits + cache.index_bits else "offset")
            r = pygame.Rect(int(x0 + 14 + i * bw), y0 + 72, int(bw) - 2, 28)
            pygame.draw.rect(L, WARNA[medan] if rec else WARNA["kosong"], r)
            if biner:
                self.teks(biner[i], r.centerx, r.centery, self.f_normal, tengah=True)
        cx = x0 + 14
        for nama, bit, nilai in (("tag", cache.tag_bits, d["tag"] if d else None),
                                 ("index", cache.index_bits, d["index"] if d else None),
                                 ("offset", cache.offset_bits, d["offset"] if d else None)):
            isi = f"{nama} = {nilai} (0x{nilai:X}), {bit} bit" if d else f"{nama}: {bit} bit"
            cw = 190 if nama != "offset" else 170
            pygame.draw.rect(L, WARNA[nama], (cx, y0 + 106, cw - 6, 24), border_radius=4)
            self.teks(isi, cx + 6, y0 + 110, self.f_kecil)
            cx += cw
        # grid set
        kolom = min(16, cache.num_sets)
        baris = math.ceil(cache.num_sets / kolom)
        sel = max(6, min(24, 124 // baris))
        gx, gy = x0 + 14, y0 + 144
        for i in range(cache.num_sets):
            cx0, cy0 = gx + (i % kolom) * sel, gy + (i // kolom) * sel
            tags = list(cache.sets[i].keys())
            lebar_slot = sel / cache.ways
            for j in range(cache.ways):
                terisi = j >= cache.ways - len(tags)
                warna = WARNA["isi"] if terisi else WARNA["kosong"]
                if d and i == d["index"] and j == cache.ways - 1:
                    warna = WARNA[d["label"]]
                pygame.draw.rect(L, warna, (int(cx0 + j * lebar_slot), cy0, math.ceil(lebar_slot), sel))
            pygame.draw.rect(L, WARNA["garis_muda"], (cx0, cy0, sel, sel), 1)
        if d:
            i = d["index"]
            pygame.draw.rect(L, WARNA["teks"], (gx + (i % kolom) * sel, gy + (i // kolom) * sel, sel, sel), 3)
        # rincian set terpilih
        dx = gx + kolom * sel + 18
        if d:
            tags = list(cache.sets[d["index"]].keys())
            self.teks(f"Set {d['index']}", dx, gy - 2, self.f_tebal)
            if cache.ways == 1:
                self.teks(f"Blok: tag {tags[0]} (0x{tags[0]:X})" if tags else "Blok: kosong", dx, gy + 20, self.f_kecil)
            else:
                lru = tags[0] if len(tags) == 2 else None
                mru = tags[-1] if tags else None
                self.teks(f"Lama (LRU): {('tag %d (0x%X)' % (lru, lru)) if lru is not None else 'kosong'}", dx, gy + 20, self.f_kecil)
                self.teks(f"Baru (MRU): {('tag %d (0x%X)' % (mru, mru)) if mru is not None else 'kosong'}", dx, gy + 40, self.f_kecil)
            if d["terusir"] is not None and not d["hit"]:
                self.teks(f"Diusir: tag {d['terusir']} (0x{d['terusir']:X})", dx, gy + 62, self.f_kecil, WARNA["galat"])
        else:
            self.teks("Set terpilih: -", dx, gy - 2, self.f_tebal)
        if cache.ways == 2:
            self.teks("Tiap set: kiri = LRU, kanan = MRU", dx, gy + 86, self.f_kecil, WARNA["redup"])
        # statistik
        st = s.statistik()[kunci]
        by = y0 + 280
        self.teks(f"Akses {ribu(st['akses'])}    Hit {ribu(st['hit'])}    Miss {ribu(st['miss'])}    Hit rate {f2(st['hit_rate'] * 100)}%", x0 + 14, by, self.f_tebal)
        self.teks(f"Miss: compulsory {ribu(st['miss_compulsory'])}    capacity {ribu(st['miss_capacity'])}    conflict {ribu(st['miss_conflict'])}", x0 + 14, by + 26, self.f_normal)
        f = 1.0 if kunci == "dm" else s.faktor
        amat = f"{f2(st['amat'], 3)}" if st["amat"] is not None else "-"
        self.teks(f"AMAT {amat} siklus relatif  (waktu hit {s.hit_time * f:g}, penalti miss {s.miss_penalty:g})", x0 + 14, by + 52, self.f_normal)
        c = s.biaya()[kunci]
        self.teks(f"Biaya relatif: {ribu(c['total_bits'])} bit, {c['tag_comparators']} komparator tag, {c['lru_bits']} bit LRU", x0 + 14, by + 78, self.f_normal)

    def log(self, x0, y0):
        L, s = self.layar, self.sesi
        kol = [x0, x0 + 50, x0 + 160, x0 + 290, x0 + 430, x0 + 560]
        for x, t in zip(kol, ("No", "Alamat", "DM: set", "DM: hasil", "2-way: set", "2-way: hasil")):
            self.teks(t, x, y0, self.f_tebal)
        pygame.draw.line(L, WARNA["garis_muda"], (x0, y0 + 20), (x0 + 700, y0 + 20))
        for k, rec in enumerate(s.riwayat[-5:]):
            y = y0 + 26 + k * 24
            self.teks(str(rec["no"]), kol[0], y, self.f_normal)
            self.teks(f"0x{rec['addr']:0{max(4, (s.addr_bits + 3) // 4)}X}", kol[1], y, self.f_normal)
            for kunci, xs, xh in (("dm", kol[2], kol[3]), ("tw", kol[4], kol[5])):
                d = rec[kunci]
                self.teks(str(d["index"]), xs, y, self.f_normal)
                pygame.draw.rect(L, WARNA[d["label"]], (xh - 4, y - 2, 120, 20), border_radius=4)
                self.teks("hit" if d["hit"] else f"miss ({d['label']})", xh, y, self.f_kecil)

    def legenda(self, x0, y0):
        self.teks("Arti warna", x0, y0, self.f_tebal)
        for k, (nama, ket) in enumerate(KETERANGAN_LABEL.items()):
            y = y0 + 26 + k * 24
            pygame.draw.rect(self.layar, WARNA[nama], (x0, y, 16, 16))
            self.teks(ket, x0 + 24, y, self.f_kecil)
        pygame.draw.rect(self.layar, WARNA["isi"], (x0, y0 + 26 + 4 * 24, 16, 16))
        self.teks("blok terisi (belum diakses terakhir)", x0 + 24, y0 + 26 + 4 * 24, self.f_kecil)

    # ---------- loop ----------
    def jalankan(self):
        jam = pygame.time.Clock()
        jalan = True
        while jalan:
            for e in pygame.event.get():
                jalan = self.proses_event(e) and jalan
            self.tick(pygame.time.get_ticks())
            self.gambar()
            pygame.display.flip()
            jam.tick(30)
        pygame.quit()


if __name__ == "__main__":
    Aplikasi().jalankan()
