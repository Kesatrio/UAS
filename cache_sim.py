"""Simulator cache memory sederhana (trace-driven).

Mendukung:
  - Baseline : direct-mapped (ways = 1)
  - Usulan   : 2-way set-associative dengan penggantian LRU (ways = 2)
  - Kontribusi orisinal kelompok: pengklasifikasi miss model 3C
    (compulsory / capacity / conflict) + model biaya relatif.

Model: hanya membaca (read-only), tidak ada write policy, tidak ada waktu fisik.
Satuan waktu = "siklus relatif" menurut asumsi di config.json.
"""
from collections import OrderedDict


class Cache:
    def __init__(self, size_bytes=1024, block_bytes=16, ways=1, address_bits=16):
        assert size_bytes % (block_bytes * ways) == 0, "ukuran harus kelipatan blok*ways"
        self.size_bytes = size_bytes
        self.block_bytes = block_bytes
        self.ways = ways
        self.address_bits = address_bits
        self.num_blocks = size_bytes // block_bytes
        self.num_sets = self.num_blocks // ways
        self.offset_bits = block_bytes.bit_length() - 1
        self.index_bits = self.num_sets.bit_length() - 1
        self.tag_bits = address_bits - self.index_bits - self.offset_bits
        # tiap set: OrderedDict tag -> True, urutan = dari paling lama dipakai (LRU) ke paling baru (MRU)
        self.sets = [OrderedDict() for _ in range(self.num_sets)]
        self.reset_stats()

    # ---- statistik ----
    def reset_stats(self):
        self.accesses = 0
        self.hits = 0
        self.misses = 0

    def split(self, addr):
        """Pecah alamat menjadi (tag, index, offset)."""
        offset = addr & (self.block_bytes - 1)
        index = (addr >> self.offset_bits) & (self.num_sets - 1)
        tag = addr >> (self.offset_bits + self.index_bits)
        return tag, index, offset

    def access(self, addr):
        """Kembalikan True jika hit, False jika miss. Perbarui state LRU."""
        assert 0 <= addr < (1 << self.address_bits), "alamat di luar rentang"
        tag, index, _ = self.split(addr)
        s = self.sets[index]
        self.accesses += 1
        if tag in s:
            s.move_to_end(tag)  # jadikan MRU
            self.hits += 1
            return True
        self.misses += 1
        if len(s) >= self.ways:
            s.popitem(last=False)  # buang LRU (elemen paling depan)
        s[tag] = True
        return False

    # ---- model biaya relatif (jumlah bit & komparator) ----
    def cost(self):
        data_bits = self.num_blocks * self.block_bytes * 8
        valid_bits = self.num_blocks
        tag_total = self.num_blocks * self.tag_bits
        # LRU 2-way: 1 bit per set. Direct-mapped: 0. (untuk ways>2 tidak dimodelkan)
        lru_bits = self.num_sets if self.ways == 2 else 0
        return {
            "ways": self.ways,
            "sets": self.num_sets,
            "offset_bits": self.offset_bits,
            "index_bits": self.index_bits,
            "tag_bits": self.tag_bits,
            "tag_comparators": self.ways,
            "lru_bits": lru_bits,
            "total_bits": data_bits + valid_bits + tag_total + lru_bits,
        }


class MissClassifier:
    """Mengklasifikasi tiap miss ke compulsory / capacity / conflict (model 3C).

    - compulsory : blok belum pernah diakses sebelumnya.
    - capacity   : bukan compulsory, dan juga miss pada cache fully-associative LRU
                   berukuran sama (jumlah blok sama).
    - conflict   : bukan compulsory, tetapi hit pada fully-associative LRU
                   (miss hanya karena pemetaan terbatas).
    """

    def __init__(self, cache):
        self.cache = cache
        self.seen_blocks = set()
        self.fa = OrderedDict()  # fully-associative LRU, kapasitas = num_blocks
        self.counts = {"compulsory": 0, "capacity": 0, "conflict": 0}
        self.last_label = None  # label akses terakhir: hit / compulsory / capacity / conflict

    def access(self, addr):
        block = addr >> self.cache.offset_bits
        hit = self.cache.access(addr)
        fa_hit = block in self.fa
        if fa_hit:
            self.fa.move_to_end(block)
        else:
            if len(self.fa) >= self.cache.num_blocks:
                self.fa.popitem(last=False)
            self.fa[block] = True
        if hit:
            self.last_label = "hit"
        else:
            if block not in self.seen_blocks:
                self.last_label = "compulsory"
            elif not fa_hit:
                self.last_label = "capacity"
            else:
                self.last_label = "conflict"
            self.counts[self.last_label] += 1
        self.seen_blocks.add(block)
        return hit


def run_trace(cache, trace, classify=True):
    """Jalankan trace pada cache. Kembalikan dict hasil."""
    cache.reset_stats()
    clf = MissClassifier(cache) if classify else None
    for a in trace:
        if clf:
            clf.access(a)
        else:
            cache.access(a)
    n = cache.accesses
    res = {
        "accesses": n,
        "hits": cache.hits,
        "misses": cache.misses,
        "hit_rate": cache.hits / n if n else 0.0,
        "miss_rate": cache.misses / n if n else 0.0,
    }
    if clf:
        res.update({f"miss_{k}": v for k, v in clf.counts.items()})
        assert sum(clf.counts.values()) == cache.misses, "klasifikasi harus menjumlah ke total miss"
    return res


def amat(hit_rate, hit_time, miss_penalty):
    """Average Memory Access Time dalam siklus relatif (model, bukan waktu fisik)."""
    return hit_time + (1.0 - hit_rate) * miss_penalty
