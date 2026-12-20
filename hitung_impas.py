"""Menghitung faktor impas waktu hit 2-way terhadap direct-mapped.

2-way lebih baik (AMAT lebih kecil) selama:  f * H_dm + (1 - hit2) * P  <  H_dm + (1 - hit_dm) * P
sehingga faktor impas f* = 1 + P * (hit2 - hit_dm) / H_dm.
Semua dalam satuan siklus relatif (asumsi model, bukan waktu fisik).
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
H, P = cfg["hit_time_dm"], cfg["miss_penalty"]

rows = list(csv.DictReader(open(os.path.join(HERE, "results", "hasil_final.csv"), encoding="utf-8")))
out = []
for w in ["sekuensial", "acak", "loop_konflik"]:
    dm = next(r for r in rows if r["workload"] == w and r["desain"] == "baseline_DM")
    tw = next(r for r in rows if r["workload"] == w and r["desain"] == "usulan_2way_LRU")
    hr_dm = int(dm["hits"]) / int(dm["accesses"])
    hr_tw = int(tw["hits"]) / int(tw["accesses"])
    f_star = 1 + P * (hr_tw - hr_dm) / H
    out.append({"workload": w, "hit_rate_DM": round(hr_dm, 4), "hit_rate_2way": round(hr_tw, 4),
                "faktor_impas": round(f_star, 4)})

path = os.path.join(HERE, "results", "impas_final.csv")
with open(path, "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    wr.writeheader()
    wr.writerows(out)
for r in out:
    print(r)
