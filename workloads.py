"""Pembangkit trace alamat (read-only, per kata 4 byte, alamat 16 bit)."""
import random

WORD = 4


def sequential(total_bytes=8192, passes=2, base=0):
    """Membaca array berurutan, diulang `passes` kali. Ukuran > cache (1 KB)."""
    return [base + off for _ in range(passes) for off in range(0, total_bytes, WORD)]


def random_access(region_bytes=2048, n=4096, seed=2026, base=0):
    """Akses acak seragam pada region `region_bytes` (default 2x ukuran cache)."""
    rng = random.Random(seed)
    words = region_bytes // WORD
    return [base + rng.randrange(words) * WORD for _ in range(n)]


def conflict_loop(words=64, iterations=20, stride=1024, base=0):
    """Loop yang bergantian membaca a[i] dan b[i] dengan b = a + stride.

    Jika stride = ukuran cache (1024 B), a[i] dan b[i] jatuh ke set yang sama
    pada direct-mapped, sehingga saling mengusir (ping-pong).
    """
    trace = []
    for _ in range(iterations):
        for i in range(words):
            trace.append(base + i * WORD)
            trace.append(base + stride + i * WORD)
    return trace


WORKLOADS = {
    "sekuensial": sequential,
    "acak": random_access,
    "loop_konflik": conflict_loop,
}
