"""Menjalankan eksperimen: baseline (direct-mapped) vs usulan (2-way LRU) pada 3 workload.

Contoh:
    python run_experiments.py --tag final --random-region 2048
    python run_experiments.py --tag awal_v1 --random-region 1024
"""
import argparse
import csv
import json
import os

from cache_sim import Cache, run_trace, amat
import workloads as W

HERE = os.path.dirname(os.path.abspath(__file__))


def load_config():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def build_traces(cfg, random_region):
    return {
        "sekuensial": W.sequential(total_bytes=8192, passes=2),
        "acak": W.random_access(region_bytes=random_region, n=4096, seed=cfg["random_seed"]),
        "loop_konflik": W.conflict_loop(words=64, iterations=20, stride=cfg["cache_size_bytes"]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="final")
    ap.add_argument("--random-region", type=int, default=2048)
    args = ap.parse_args()

    cfg = load_config()
    designs = {"baseline_DM": 1, "usulan_2way_LRU": 2}
    traces = build_traces(cfg, args.random_region)

    rows = []
    for wname, trace in traces.items():
        for dname, ways in designs.items():
            c = Cache(cfg["cache_size_bytes"], cfg["block_size_bytes"], ways, cfg["address_bits"])
            r = run_trace(c, trace, classify=True)
            ht = cfg["hit_time_dm"] * (cfg["hit_time_2way_factor"] if ways == 2 else 1.0)
            r.update({
                "workload": wname,
                "desain": dname,
                "hit_time": ht,
                "AMAT_relatif": round(amat(r["hit_rate"], ht, cfg["miss_penalty"]), 4),
            })
            rows.append(r)

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    out = os.path.join(HERE, "results", f"hasil_{args.tag}.csv")
    cols = ["workload", "desain", "accesses", "hits", "misses", "hit_rate", "miss_rate",
            "miss_compulsory", "miss_capacity", "miss_conflict", "hit_time", "AMAT_relatif"]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(r[k], 4) if isinstance(r[k], float) else r[k]) for k in cols})

    # sensitivitas: faktor waktu hit 2-way dari 1.0 sampai 1.5
    sens = []
    for wname, trace in traces.items():
        base = next(r for r in rows if r["workload"] == wname and r["desain"] == "baseline_DM")
        prop = next(r for r in rows if r["workload"] == wname and r["desain"] == "usulan_2way_LRU")
        for factor in [1.0, 1.1, 1.2, 1.3, 1.5]:
            a_dm = amat(base["hit_rate"], cfg["hit_time_dm"], cfg["miss_penalty"])
            a_2w = amat(prop["hit_rate"], cfg["hit_time_dm"] * factor, cfg["miss_penalty"])
            sens.append({"workload": wname, "faktor_hit_time_2way": factor,
                         "AMAT_DM": round(a_dm, 4), "AMAT_2way": round(a_2w, 4),
                         "lebih_baik": "2-way" if a_2w < a_dm else ("sama" if a_2w == a_dm else "DM")})
    with open(os.path.join(HERE, "results", f"sensitivitas_{args.tag}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sens[0].keys()))
        w.writeheader()
        w.writerows(sens)

    # biaya relatif
    costs = {n: Cache(cfg["cache_size_bytes"], cfg["block_size_bytes"], k, cfg["address_bits"]).cost()
             for n, k in designs.items()}
    with open(os.path.join(HERE, "results", f"biaya_{args.tag}.json"), "w", encoding="utf-8") as f:
        json.dump(costs, f, indent=2)

    print(f"[{args.tag}] region acak = {args.random_region} B")
    for r in rows:
        print(f"{r['workload']:13s} {r['desain']:16s} hit={r['hit_rate']:.4f} miss={r['misses']:5d} "
              f"C/Cap/Conf={r['miss_compulsory']}/{r['miss_capacity']}/{r['miss_conflict']} AMAT={r['AMAT_relatif']}")
    print(json.dumps(costs, indent=1))


if __name__ == "__main__":
    main()
