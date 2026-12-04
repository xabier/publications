#!/usr/bin/env python3
"""
Redraw the concept map: groups and positions for /explore/  ->  data/explore/layout.json

Not part of the normal build. Run it when the map should be redrawn, for instance when
validate_site.py reports concepts that are not in the layout. EVERY CONCEPT MOVES when the
map is redrawn, and the groups can change: look at the result before committing it.

  python3 explore_layout.py            print the groups it finds, write nothing
  python3 explore_layout.py --write    also write data/explore/layout.json

Needs numpy and networkx (3.4 or later, for ForceAtlas2):  pip install numpy networkx

Method (see private/explorer-draft/concept-communities.ipynb for the first run and its checks):
  network      concepts used in two or more publications; a tie when the cosine similarity of their
               publication profiles is 0.2 or more and they share two publications
  groups       Louvain at resolution 1.0 from 60 random starts; a concept goes to the group it lands
               in most often (consensus); "core" when it stays there in 80% of the pairings or more
  positions    ForceAtlas2 (LinLog), turned so that the long side is horizontal, fitted to the
               canvas, then every concept keeps an oval of free room for its name
The names of the groups are in data/site.json -> explore.groups (by a concept that anchors each).
"""
import collections
import datetime
import itertools
import json
import math
import os
import sys

import numpy as np
import networkx as nx

import explore

RUNS, RESOLUTION, TIE = 60, 1.0, 0.2
W, H = explore.W, explore.H


def ari(a, b):
    n = len(a)
    ct = collections.Counter(zip(a, b)); sa = collections.Counter(a); sb = collections.Counter(b)
    comb = lambda x: x * (x - 1) / 2
    idx = sum(comb(v) for v in ct.values()); ea = sum(comb(v) for v in sa.values()); eb = sum(comb(v) for v in sb.values())
    exp = ea * eb / comb(n); mx = (ea + eb) / 2
    return (idx - exp) / (mx - exp) if mx != exp else 1.0


def main(write=False):
    site = json.load(open(os.path.join(explore.ROOT, "data", "site.json"), encoding="utf-8"))
    items = json.load(open(os.path.join(explore.ROOT, "publications.json"), encoding="utf-8"))["items"]
    counted, _ = explore.count(items)
    if counted is None:
        sys.exit("pdftotext is not installed")
    for c in counted.values():
        c["n"] = len(c["pubs"])
    L = [c for c in sorted(counted, key=lambda c: (-counted[c]["n"], c)) if counted[c]["n"] >= explore.MIN_MAP]
    NP = np.array([counted[c]["n"] for c in L]); n = len(L)
    sim, shared = explore.relate(L, counted)
    G = nx.Graph(); G.add_nodes_from(range(n))
    for i, a in enumerate(L):
        for j in range(i + 1, n):
            s = sim[a].get(L[j], 0)
            if s >= TIE and shared[a][L[j]] >= 2:
                G.add_edge(i, j, weight=float(s))
    print(f"{n} concepts, {G.number_of_edges()} ties")

    # ---- groups: consensus of many Louvain runs
    labs, qs = [], []
    for seed in range(RUNS):
        parts = nx.community.louvain_communities(G, weight="weight", resolution=RESOLUTION, seed=seed)
        lab = np.zeros(n, int)
        for k, s in enumerate(parts):
            for i in s:
                lab[i] = k
        labs.append(lab); qs.append(nx.community.modularity(G, parts, weight="weight"))
    agree = np.mean([ari(list(labs[i]), list(labs[j])) for i, j in itertools.combinations(range(0, RUNS, 2), 2)])
    co = np.zeros((n, n))
    for lab in labs:
        co += lab[:, None] == lab[None, :]
    co /= RUNS
    Hc = nx.Graph(); Hc.add_nodes_from(range(n))
    for i in range(n):
        for j in range(i + 1, n):
            if co[i, j] >= 0.5:
                Hc.add_edge(i, j, weight=float(co[i, j]))
    parts = sorted(nx.community.louvain_communities(Hc, weight="weight", seed=0), key=lambda s: -len(s))
    g = np.zeros(n, int)
    for k, s in enumerate(parts):
        for i in s:
            g[i] = k
    own = np.array([np.mean([co[i, j] for j in range(n) if j != i and g[j] == g[i]]) if np.sum(g == g[i]) > 1 else 0.0
                    for i in range(n)])
    core = own >= 0.8
    bigs = [k for k in range(len(parts)) if len(parts[k]) >= 3]
    alt = []
    for i in range(n):
        sc = {k: float(np.mean([co[i, j] for j in range(n) if g[j] == k and j != i])) for k in bigs if k != g[i]}
        k2 = max(sc, key=sc.get) if sc else int(g[i])
        alt.append([int(k2), round(sc.get(k2, 0.0), 2)])
    print(f"modularity {np.mean(qs):.3f}; agreement between runs (adjusted Rand index) {agree:.2f}")
    for k in bigs:
        mem = sorted(parts[k], key=lambda i: -NP[i])
        print(f"  group {k}: {len(mem)} concepts, {int(sum(core[i] for i in mem))} always together: "
              + ", ".join(L[i] for i in mem[:8]))
    print("  on a border:", ", ".join(L[i] for i in range(n) if not core[i] and g[i] in bigs))
    print("  alone:", ", ".join(L[i] for i in range(n) if g[i] not in bigs) or "none")

    # ---- positions
    big = sorted(max(nx.connected_components(G), key=len))
    pos = nx.forceatlas2_layout(G.subgraph(big), weight="weight", max_iter=1500, scaling_ratio=2.0, gravity=1.0,
                                linlog=True, seed=4)
    P = np.zeros((n, 2))
    for i in big:
        P[i] = pos[i]
    for i in range(n):
        if i not in pos:        # not tied to the rest: beside the concepts it shares most with
            near = sorted(big, key=lambda j: -sim[L[i]].get(L[j], 0))[:3]
            P[i] = P[near].mean(0)
    P = P - P.mean(0)
    _, _, vt = np.linalg.svd(P, full_matrices=False)
    P = P @ vt.T                                    # long side horizontal
    orient = site.get("explore", {}).get("orient", {})
    if orient.get("right") in L and P[L.index(orient["right"]), 0] < 0:
        P[:, 0] *= -1
    if orient.get("top") in L and P[L.index(orient["top"]), 1] > 0:
        P[:, 1] *= -1
    lo, hi = np.percentile(P, 1, axis=0), np.percentile(P, 99, axis=0)
    P = ((P - lo) / (hi - lo)) * [W - 280, H - 90] + [70, 45]
    R = np.array([4 + 2.0 * math.sqrt(k) for k in NP])
    LW = np.array([(8.3 if NP[i] >= 20 else 6.9) * len(L[i]) / 0.75 for i in range(n)])
    named = NP >= 6                                 # these get room for their name at the opening zoom
    HX = np.where(named, R + LW / 2 + 5, R + 7); OFF = np.where(named, LW / 2 + 2, 0); HY = np.maximum(R, 9) + 5
    for _ in range(1500):
        moved = 0
        for i in range(n):
            for j in range(i + 1, n):
                dx, dy = P[j] - P[i]; dx += OFF[j] - OFF[i]; ax, ay = HX[i] + HX[j], HY[i] + HY[j]
                a_, b_ = dx / ax, dy / ay; dn = math.hypot(a_, b_) or 0.001
                if dn < 0.995:
                    sh = (1 - dn) / 2 * 0.5; ux, uy = a_ / dn, b_ / dn
                    P[i] -= [ux * sh * ax, uy * sh * ay]; P[j] += [ux * sh * ax, uy * sh * ay]; moved += 1
        P[:, 0] = np.minimum(np.maximum(P[:, 0], R + 12), W - R - np.where(named, LW, 0) - 10)
        P[:, 1] = P[:, 1].clip(40, H - 34)
        if not moved:
            break

    old = explore._load(os.path.join(explore.DATA, "layout.json"), {}).get("concepts", {})
    both = [c for c in L if c in old]
    if both:
        print(f"against the layout in use: {len(L) - len(both)} new concepts; groups agree "
              f"{ari([old[c]['g'] for c in both], [int(g[L.index(c)]) for c in both]):.2f} (1 = the same groups)")
    out = {"_about": "Positions and groups of the concept map (/explore/). Written by explore_layout.py; read by explore.py. "
                     "x, y: place on a 1200 by 820 canvas. g: community number. core: 1 when the concept fell in that "
                     "community in at least 80% of the pairings over the runs. alt: [closest other community, share of pairings with it].",
           "generated": datetime.date.today().isoformat(),
           "method": {"network": f"concepts used in {explore.MIN_MAP} or more publications; ties: cosine similarity >= {TIE} and two publications in common",
                      "ties": G.number_of_edges(),
                      "communities": f"Louvain, resolution {RESOLUTION}, consensus of {RUNS} random starts (networkx {nx.__version__})",
                      "layout": "ForceAtlas2, LinLog mode, gravity 1, 1500 iterations, seed 4; turned so the long side is horizontal; room made for names"},
           "concepts": {L[i]: {"x": round(float(P[i, 0]), 1), "y": round(float(P[i, 1]), 1), "g": int(g[i]),
                               "core": int(core[i]), "alt": alt[i]} for i in range(n)}}
    if write:
        path = os.path.join(explore.DATA, "layout.json")
        json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print("written", path, "- now run build_site.py and look at /explore/ before committing")
    else:
        print("nothing written (use --write)")


if __name__ == "__main__":
    main("--write" in sys.argv)
