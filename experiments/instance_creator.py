# star_instance_creator
import math
import random
import numpy as np
import os
import re
import argparse
from instance import Instance
from ilp import ILPSolver

def assign_capacity(rel_c,p):
    return max(1,math.ceil(rel_c*p)) # corner case

def assign_trt():
    return random.randint(5, 20) # (5,20) are typical traversal times of urban to suburban areas without congestion at 50 km/h


### Create a synthetic instance with a star graph:
def create_star_instance(n: int = 10, # number of vertices
                         rel_p: float = 1.0, # number of paths relative to the number of vertices
                         rel_c: float = 0.0, # capacity (0 assigns capacity of one; 1 is equivalent to uncapacitated)
                         rel_d: float = 1.0, # percentage of the minimum deadline the assigned paths require.
                         mode="both"):
    #
    assert n >= 3, "At least 3 nodes are required for a star graph."

    V = [f'v{i+1}' for i in range(n)]
    center = V[0]
    Adj = {}
    trt = {}
    d = {}
    c = {}

    p = int(round(rel_p*n))

    # assign capacities
    c[V[0]] = assign_capacity(rel_c,p)
    for v in V[1:]:
        c[v] = 2

    # Create star connections
    for v in V[1:]:
        if mode == "undir":
            edge_type = 'undirected'
        elif mode == "both":
            edge_type = random.choice(['undirected', 'bidirected'])
        else:
            edge_type = random.choice(['undirected', 'undirected', 'forward', 'backward', 'bidirected', 'bidirected'])

        if edge_type == 'undirected':
            Adj[(center, v)] = 1
            Adj[(v, center)] = 1
            t = assign_trt()
            trt[(center, v)] = trt[(v, center)] = t

        elif edge_type == 'forward':
            Adj[(center, v)] = -1
            t = assign_trt()
            trt[(center, v)] = t

        elif edge_type == 'backward':
            Adj[(v, center)] = -1
            t = assign_trt()
            trt[(v, center)] = t

        elif edge_type == 'bidirected':
            Adj[(center, v)] = -1
            Adj[(v, center)] = -1
            t1 = assign_trt()
            t2 = assign_trt()
            trt[(center, v)] = t1
            trt[(v, center)] = t2


    count_paths = {}
    prec_trt = {}
    for (v,w) in trt.keys():
        count_paths[(v,w)] = 0
        prec_trt[(v,w)] = 0

    # Create p random paths
    paths = {}
    for i in range(1, p + 1):
        path_name = f'P{i}'
        if mode in ["undir","both"]:
            start = random.choice(V)
            end = random.choice(V)
            while start == end:
                end = random.choice(V)
            paths[path_name] = (start,end)
            if start == center or end == center:
                count_paths[(start,end)] += 1
            else:
                count_paths[(start,center)] += 1
                count_paths[(center,end)] += 1
                prec_trt[(center,end)] = max(prec_trt[(center,end)],trt[(start,center)])
        else:
            # mode is all
            Vout = [v for v in V[1:] if (center,v) in trt]
            Vin = [v for v in V[1:] if (v,center) in trt]
            found = False
            if Vout:
                while not found:
                    start = random.choice(V)
                    if start == center:
                        end = random.choice(Vout)
                        path = (start, end)
                        found = True
                    else:
                        if start in Vin:
                            if random.random() < 0.5:
                                path = (start, center)
                                found = True
                            else:
                                end = random.choice(Vout)
                                if start != end:
                                    path = (start, end)
                                    found = True
            else:
                if Vin:
                    start = random.choice(Vin)
                    path = (start, center)
                    found = True

            paths[path_name] = path
            (start, end) = path

            if start == center or end == center:
                count_paths[(start,end)] += 1
            else:
                count_paths[(start,center)] += 1
                count_paths[(center,end)] += 1
                prec_trt[(center,end)] = max(prec_trt[(center,end)],trt[(start,center)])

    for (v, w) in trt.keys():
        x = trt[(v, w)]
        if Adj[(v, w)] == -1:
            d[(v, w)] = int(round(rel_d * (x + max(prec_trt[(v, w)],count_paths[(v, w)]))))
        else:
            d[(v, w)] = d[(w, v)] = int(round(rel_d * (x + max(prec_trt[(v, w)], count_paths[(v, w)] + count_paths[(w, v)]))))

    return {
        'V': V,
        'Adj': Adj,
        'trt': trt,
        'c': c,
        'd': d,
        'paths': paths,
    }


def add_star_instance(n=10,
                      p=0.5,
                      c=0.1,
                      d=1,
                      mode="both",
                      index=None):
    def tdr(a: float):
        return f"{int(a*100):03d}"

    folder_raw = f"instances/star/{mode}/raw"

    def get_next_instance_index():
        # Finds the next available index for instance files
        pattern = re.compile(rf"I_{n:02d}_{tdr(p)}_{tdr(c)}_{tdr(d)}-(\d+)\.json")
        existing = [f for f in os.listdir(folder_raw) if pattern.match(f)]
        indices = [int(pattern.match(f).group(1)) for f in existing]
        return max(indices, default=-1) + 1

    if mode not in ["all", "undir", "both"]:
        mode = "all"
    os.makedirs(folder_raw, exist_ok=True)

    instance = create_star_instance(n=n, rel_p=p, rel_c=c, rel_d=d, mode=mode)
    Ix = Instance(**instance)
    if index is None:
        index = get_next_instance_index()
    instance_id = f"star/{mode}/raw/I_{n:02d}_{tdr(p)}_{tdr(c)}_{tdr(d)}-{index}"
    Ix.set_instance_id(instance_id)
    Ix.write_to_file()
    print(f"Instance  {instance_id} saved")


### Create synthetic path instance
def create_path_instance(n: int = 10, # number of vertices
                         rel_p: float = 1.0, # number of paths relative to the number of vertices
                         rel_c: float = 0.0, # capacity (0 assigns capacity of one; 1 is equivalent to uncapacitated)
                         rel_d: float = 1.0, # percentage of the minimum deadline the assigned paths require.
                         rel_l: float = 0.2, # length of the paths
                         mode="all"):
    V = [f'v{i+1}' for i in range(n)]
    node_idx = {v: i for i, v in enumerate(V)}  # map node name to index
    Adj = {}
    trt = {}
    d = {}
    c = {}
    p = int(round(rel_p*n))
    l = int(round(rel_l*n))

    # Create edges between consecutive nodes v_i and v_{i+1}
    for i in range(n - 1):
        u = V[i]
        w = V[i + 1]

        if mode=="undir":
            edge_type = random.choice(['undirected'])
        else:
            if mode=="both":
                edge_type = random.choice(['undirected', 'bidirected'])
            else:
                mode = "all"
                edge_type = random.choice(['undirected', 'undirected', 'forward', 'backward', 'bidirected', 'bidirected'])


        if edge_type == 'undirected':
            Adj[(u,w)] = 1
            Adj[(w,u)] = 1
            t = assign_trt()
            trt[(u, w)] = trt[(w, u)] = t

        elif edge_type == 'forward':
            Adj[(u,w)] = -1
            t = assign_trt()
            trt[(u, w)] = t

        elif edge_type == 'backward':
            Adj[(w,u)] = -1
            t = assign_trt()
            trt[(w, u)] = t

        elif edge_type == 'bidirected':
            Adj[(u,w)] = -1
            Adj[(w,u)] = -1
            t1 = assign_trt()
            t2 = assign_trt()
            trt[(u, w)] = t1
            trt[(w, u)] = t2

    # Generate paths (by choosing start and end nodes)
    paths = {}
    paths_idx = {}

    for i in range(1, p+1):
        path_name = f'P{i}'
        valid = False
        while not valid:
            start_idx = random.randint(0, n - 1)

            rl = 0
            if start_idx<n-1:
                u = start_idx
                while ((V[u],V[u+1]) in Adj.keys()) and (rl<l):
                    rl += 1
                    u = start_idx + rl
                    if u>=n-1:
                        break

            ll = 0
            if start_idx>0:
                u = start_idx
                while ((V[u],V[u-1]) in Adj.keys()) and (ll<l):
                    ll+= 1
                    u = start_idx - ll
                    if u<=0:
                        break

            if max(rl,ll) >= 1:
                if rl == ll:
                    if random.random() < 0.5:
                        end_idx = start_idx+rl
                    else:
                        end_idx = start_idx-ll
                else:
                    end_idx = start_idx+rl if rl > ll else  start_idx-ll
                valid = True

        paths[path_name] = (V[start_idx], V[end_idx])
        paths_idx[path_name] = (start_idx, end_idx)

    # assigning travel times and deadlines
    count_paths = {}
    prec_trt = {}
    Vp = {}
    for v in V:
        Vp[v] = 0
    for (v,w) in trt.keys():
        count_paths[(v,w)] = 0
        prec_trt[(v,w)] = 0

    for i in range(1, p+1):
        path_name = f'P{i}'
        (start_idx, end_idx) = paths_idx[path_name]
        sum_trt = 0
        step = 1 if end_idx > start_idx else -1
        Vp[V[start_idx]] += 1
        for j in range(start_idx, end_idx, step):
            Vp[V[j+step]] += 1
            count_paths[(V[j],V[j+step])] += 1
            sum_trt += trt[(V[j],V[j+step])]
            if prec_trt[(V[j],V[j+step])] < sum_trt:
                prec_trt[(V[j],V[j+step])] = sum_trt

    for (v, w) in trt.keys():
        x = trt[(v, w)]
        if Adj[(v, w)] == -1:
            d[(v, w)] = int(round(rel_d * (x + max(prec_trt[(v, w)],count_paths[(v, w)]))))
        else:
            d[(v, w)] = d[(w, v)] = int(round(rel_d * (x + max(prec_trt[(v, w)], count_paths[(v, w)] + count_paths[(w, v)]))))

    # assigning capacities
    for v in V:
        c[v] = assign_capacity(rel_c, Vp[v])

    return {
        'V': V,
        'Adj': Adj,
        'trt': trt,
        'c': c,
        'd': d,
        'paths': paths
    }

def add_path_instance(n=10,
                      p=0.5,
                      c=0.1,
                      d=1,
                      l=0.1,
                      mode="both",
                      index=None):
    def tdr(a: float):
        return f"{int(a*100):03d}"

    folder_raw = f"instances/path/{mode}/raw"

    def get_next_instance_index():
        # Finds the next available index for instance files
        pattern = re.compile(rf"I_{n:02d}_{tdr(p)}_{tdr(c)}_{tdr(d)}_{tdr(l)}-(\d+)\.json")
        existing = [f for f in os.listdir(folder_raw) if pattern.match(f)]
        indices = [int(pattern.match(f).group(1)) for f in existing]
        return max(indices, default=-1) + 1

    if mode not in ["all", "undir", "both"]:
        mode = "all"
    os.makedirs(folder_raw, exist_ok=True)

    instance = create_path_instance(n=n, rel_p=p, rel_c=c, rel_d=d, rel_l=l, mode=mode)
    Ix = Instance(**instance)
    if index is None:
        index = get_next_instance_index()
    instance_id = f"path/{mode}/raw/I_{n:02d}_{tdr(p)}_{tdr(c)}_{tdr(d)}_{tdr(l)}-{index}"
    Ix.set_instance_id(instance_id)
    Ix.write_to_file()
    print(f"Instance  {instance_id} saved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cat")
    parser.add_argument("--n", type=int, required=True, help="Number of nodes")
    parser.add_argument("--p", type=float, required=True, help="Number of paths")
    parser.add_argument("--c", type=float, required=True, help="Maximum (relative) capacity")
    parser.add_argument("--d", type=float, required=True, help="Maximum (relative) deadline")
    parser.add_argument("--l", type=float, help="Target length (only for paths)")
    parser.add_argument("--mode", type=str, default="both", choices=["all", "undir", "both"])
    parser.add_argument("--index", type=int, default=None, help="Index of instance for same parameter constellation")
    args = parser.parse_args()

    if args.cat not in ["star","path"]:
        parser.error("No valid category")
    if args.cat == "path" and args.l is None:
        parser.error("--l is required for path")

    if args.cat == "path":
        add_path_instance(n=args.n, p=args.p, c=args.c, d=args.d, l=args.l, mode=args.mode, index=args.index)
    else:
        add_star_instance(n=args.n, p=args.p, c=args.c, d=args.d, mode=args.mode, index=args.index)
