# Simulator Cache Memory: Direct-Mapped vs 2-Way Set-Associative LRU

Project Akhir Organisasi dan Arsitektur Komputer, Informatika, Fakultas Teknik, Universitas Bengkulu.

Anggota: Muhammad Afzal Saputra (G1A025049), Muhamad Kesatrio Aditya Putra (G1A025089), Aldi Mulya Fajar (G1A025091).

## Ringkasan

Simulasi berbasis jejak alamat (trace-driven) untuk membandingkan dua desain cache:

| Desain | Keterangan |
|---|---|
| Baseline | Direct-mapped, 64 set, 1 way |
| Usulan | 2-way set-associative, 32 set, penggantian LRU |

Kontribusi desain orisinal kelompok: pengklasifikasi miss model 3C (compulsory, capacity, conflict) dan model biaya relatif (jumlah bit penyimpanan serta komparator tag).

## Asumsi dan batas model

- Parameter: cache 1 KB, blok 16 B, alamat 16 bit, kata 4 B (lihat `config.json`).
- Hanya operasi baca. Tidak ada write policy, hierarki lebih dari satu level, atau memori utama yang dimodelkan.
- Waktu dinyatakan dalam siklus relatif (hit time 1, miss penalty 10). Ini asumsi model, bukan hasil pengukuran, dan tidak boleh dibaca sebagai waktu fisik.
- Biaya relatif hanya menghitung bit penyimpanan (data, tag, valid, LRU) dan jumlah komparator tag. Delay dan area fisik tidak dimodelkan.
- Klasifikasi miss memakai cache fully-associative LRU berukuran sama sebagai acuan.

## Struktur berkas

| Berkas | Fungsi |
|---|---|
| `cache_sim.py` | Kelas `Cache`, `MissClassifier`, `run_trace`, `amat` |
| `workloads.py` | Pembangkit tiga workload: sekuensial, acak, loop konflik |
| `config.json` | Parameter cache dan asumsi waktu |
| `run_experiments.py` | Menjalankan eksperimen dan menulis CSV ke `results/` |
| `hitung_impas.py` | Menghitung faktor impas waktu hit 2-way |
| `make_figures.py` | Membuat gambar untuk laporan dan slide |
| `test_cache.py` | 14 uji fungsional, termasuk kasus batas |
| `results/` | Hasil eksperimen awal (`awal_v1`) dan final (`final`) |

## Cara menjalankan

Membutuhkan Python 3. Simulator hanya memakai pustaka standar. `matplotlib` hanya untuk membuat gambar.

```bash
python test_cache.py                                   # uji fungsional
python run_experiments.py --tag awal_v1 --random-region 1024   # eksperimen awal
python run_experiments.py --tag final --random-region 2048     # eksperimen final
python hitung_impas.py
python make_figures.py
```

Hasil dapat diulang: workload acak memakai seed tetap (2026) di `config.json`.

## Workload

| Workload | Definisi |
|---|---|
| Sekuensial | Baca array 8 KB berurutan per kata, 2 putaran |
| Acak | 4096 akses acak seragam pada region 2 KB (dua kali ukuran cache) |
| Loop konflik | Bergantian membaca `a[i]` dan `b[i]`, dengan `b = a + 1024 B`, 64 elemen, 20 iterasi |

## Revisi berbasis bukti

Eksperimen awal (`results/hasil_awal_v1.csv`) memakai region acak 1 KB. Hasilnya identik untuk kedua desain (hit rate 98,44 persen) karena seluruh region muat di cache, sehingga workload tidak membedakan desain. Region diubah menjadi 2 KB (`results/hasil_final.csv`). Riwayatnya tercatat di Git.

## Penggunaan AI

Kode, uji, dan dokumen proyek disusun dengan bantuan asisten AI generatif (Claude). Keputusan desain ditetapkan oleh ketiga anggota kelompok. Hasil diverifikasi dengan menjalankan ulang 14 uji dan eksperimen. Lihat bagian pernyataan penggunaan AI di laporan.

## Lisensi

Belum ditentukan. Proyek ini tugas perkuliahan.
