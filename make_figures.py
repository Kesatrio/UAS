"""Membuat gambar hitam-putih (grayscale) untuk laporan dan slide dari results/hasil_final.csv.

Jalankan: python make_figures.py
Keluaran: figures/diagram_blok.png, figures/hasil_eksperimen.png
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman", "Liberation Serif", "DejaVu Serif"]
plt.rcParams["font.size"] = 10


def box(ax, x, y, w, h, text, fs=9, fill="white", bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=1.2",
                                fc=fill, ec="black", lw=1.0))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.15)


def arrow(ax, x1, y1, x2, y2, label=None, both=False, lx=0, ly=0):
    style = "<->" if both else "->"
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, color="black", lw=1.0, shrinkA=0, shrinkB=0))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, fontsize=9, ha="center", va="center",
                fontstyle="italic", bbox=dict(fc="white", ec="none", pad=0.6))


def diagram_blok():
    fig, ax = plt.subplots(figsize=(6.4, 3.7))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 56)
    ax.axis("off")
    # Baris 1
    box(ax, 1, 40, 17, 12, "Alamat CPU\n(16 bit)")
    box(ax, 25, 40, 21, 12, "Pemecah alamat\ntag | index | offset")
    box(ax, 53, 40, 17, 12, "Dekoder set\n(dari index)")
    box(ax, 77, 40, 22, 12, "Array tag + valid\n(W way per set)")
    arrow(ax, 18, 46, 25, 46)
    arrow(ax, 46, 46, 53, 46)
    arrow(ax, 70, 46, 77, 46)
    # Baris 2
    box(ax, 77, 21, 22, 12, "Komparator tag\n(W = 1 atau 2)")
    box(ax, 53, 21, 17, 12, "Hit?\n(cocok dan valid)", fill="white")
    box(ax, 25, 21, 21, 12, "Kata data ke CPU\n(offset memilih kata)")
    arrow(ax, 88, 40, 88, 33)
    arrow(ax, 77, 27, 70, 27)
    arrow(ax, 53, 27, 46, 27, label="hit", ly=2.2)
    # Baris 3
    box(ax, 40, 2, 34, 13, "Penggantian blok saat miss\nDM: satu tempat tetap\n2-way: buang blok LRU", fill="white")
    box(ax, 1, 2, 28, 13, "Memori utama\n(penalti miss)", fill="white")
    arrow(ax, 61.5, 21, 61.5, 15, label="miss", lx=4.5)
    arrow(ax, 40, 8.5, 29, 8.5, both=True)
    arrow(ax, 74, 8.5, 88, 8.5)
    arrow(ax, 88, 8.5, 88, 21)
    ax.text(88, 15, "perbarui tag,\nvalid, LRU", fontsize=8.5, ha="left", va="center", fontstyle="italic",
            bbox=dict(fc="white", ec="none", pad=0.6))
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(OUT, "diagram_blok.png"), dpi=300)
    plt.close(fig)


def read_final():
    rows = []
    with open(os.path.join(HERE, "results", "hasil_final.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def hasil_eksperimen():
    rows = read_final()
    wl = ["sekuensial", "acak", "loop_konflik"]
    lab = {"sekuensial": "Sekuensial", "acak": "Acak", "loop_konflik": "Loop konflik"}
    des = [("baseline_DM", "Direct-mapped", "white", "..."), ("usulan_2way_LRU", "2-way LRU", "white", "///")]
    get = lambda w, d, k: float(next(r for r in rows if r["workload"] == w and r["desain"] == d)[k])

    fig, (a, b) = plt.subplots(1, 2, figsize=(6.4, 2.9), gridspec_kw={"width_ratios": [1, 1.15]})
    x = range(len(wl))
    wd = 0.36
    for i, (d, name, fc, ht) in enumerate(des):
        vals = [get(w, d, "hit_rate") * 100 for w in wl]
        pos = [p + (i - 0.5) * wd for p in x]
        a.bar(pos, vals, wd, label=name, fc=fc, ec="black", hatch=ht, lw=0.8)
        for p, v in zip(pos, vals):
            a.text(p, v + 2, f"{v:.2f}".replace(".", ","), ha="center", fontsize=8)
    a.set_xticks(list(x))
    a.set_xticklabels([lab[w] for w in wl], fontsize=9)
    a.set_ylabel("Hit rate (%)")
    a.set_ylim(0, 118)
    a.set_title("(a) Hit rate", fontsize=9)
    a.legend(fontsize=8.5, loc="upper left", frameon=False)
    for s in ("top", "right"):
        a.spines[s].set_visible(False)

    comp = [("miss_compulsory", "Compulsory", "white", ""), ("miss_capacity", "Capacity", "white", "///"),
            ("miss_conflict", "Conflict", "black", "")]
    labels, pos = [], []
    k = 0
    for w in wl:
        for d, name, _, _ in des:
            pos.append(k)
            labels.append("DM" if d == "baseline_DM" else "2W")
            k += 1
        k += 0.6
    bottoms = [0] * len(pos)
    for key, name, fc, ht in comp:
        vals = []
        for w in wl:
            for d, _, _, _ in des:
                vals.append(get(w, d, key))
        b.bar(pos, vals, 0.8, bottom=bottoms, label=name, fc=fc, ec="black", hatch=ht, lw=0.8)
        bottoms = [bt + v for bt, v in zip(bottoms, vals)]
    for p, t in zip(pos, bottoms):
        b.text(p, t + 45, f"{int(t)}", ha="center", fontsize=8.5)
    b.set_xticks(pos)
    b.set_xticklabels(labels, fontsize=9)
    for i, w in enumerate(wl):
        b.text(i * 2.6 + 0.5, -620, lab[w], ha="center", fontsize=9)
    b.set_ylabel("Jumlah miss")
    b.set_ylim(0, 3000)
    b.set_title("(b) Komposisi miss (model 3C)", fontsize=9)
    b.legend(fontsize=8.5, loc="upper left", frameon=False)
    for s in ("top", "right"):
        b.spines[s].set_visible(False)
    fig.tight_layout(pad=0.4)
    fig.subplots_adjust(bottom=0.24)
    fig.savefig(os.path.join(OUT, "hasil_eksperimen.png"), dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    diagram_blok()
    hasil_eksperimen()
    print("figures ok")
