# osm_instance_creator

import os
import re
import pickle

def construct_osm_model(
    city: str,
    river_names: str,
    default_speed_kmh: float = 50.0,
    flood_speed_mps: float =1.0,
    mode: str = "default"  # "default" or "river-based"
):
    import osmnx as ox
    import networkx as nx
    import math
    from shapely.geometry import Point, LineString, MultiLineString
    from shapely.ops import nearest_points

    # --- Utilities ---
    def extract_speed_kmh(data):
        val = data.get("maxspeed", default_speed_kmh)
        if isinstance(val, list):
            val = val[0]
        try:
            return float("".join(c for c in str(val) if c.isdigit() or c == '.'))
        except:
            return default_speed_kmh

    def extract_lanes(data):
        val = data.get("lanes", 1)
        if isinstance(val, list):
            val = val[0]
        try:
            return int("".join(c for c in str(val) if c.isdigit()))
        except:
            return 1

    def is_oneway(data):
        val = data.get("oneway", False)
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            return val.lower() in ["yes", "true", "1", "forward"]
        return False

    def compute_edge_deadline(u, v, G_proj, river_geoms):
        x_u, y_u = G_proj.nodes[u]['x'], G_proj.nodes[u]['y']
        x_v, y_v = G_proj.nodes[v]['x'], G_proj.nodes[v]['y']
        pt_u, pt_v = Point(x_u, y_u), Point(x_v, y_v)

        # Normalize input to a flat list of LineStrings
        flat_geoms = []

        if isinstance(river_geoms, (LineString, MultiLineString)):
            river_geoms = [river_geoms]  # wrap single geometry into a list

        for geom in river_geoms:
            if isinstance(geom, LineString):
                flat_geoms.append(geom)
            elif isinstance(geom, MultiLineString):
                flat_geoms.extend(list(geom.geoms))
            else:
                continue  # skip unsupported geometry types

        if not flat_geoms:
            return 0, None, None, 0

        min_dist = float('inf')
        closest_river_point = None
        closest_endpoint = None

        for line in flat_geoms:
            p_u, q_u = nearest_points(pt_u, line)
            dist_u = pt_u.distance(q_u)
            if dist_u < min_dist:
                min_dist = dist_u
                closest_river_point = q_u
                closest_endpoint = 'u'

            p_v, q_v = nearest_points(pt_v, line)
            dist_v = pt_v.distance(q_v)
            if dist_v < min_dist:
                min_dist = dist_v
                closest_river_point = q_v
                closest_endpoint = 'v'

        if flood_speed_mps <= 0:
            raise ValueError("flood_speed_mps must be positive")

        deadline_seconds = int(min_dist / flood_speed_mps)
        return deadline_seconds, closest_river_point, closest_endpoint, min_dist

    # --- Fetch city and river geometry ---
    city_gdf = ox.geocode_to_gdf(city)
    city_polygon = city_gdf.loc[0, 'geometry']
    river_tags = {'waterway': ['river', 'stream']}
    rivers = ox.features.features_from_polygon(city_polygon, river_tags)
    river_lines = rivers[rivers.geometry.type.isin(['LineString', 'MultiLineString'])]

    # --- Load Graph ---
    G = ox.graph_from_place({"city": city.split(",")[0], "country": "Germany"}, network_type="drive")
    nodes = list(G.nodes)

    V_idx = {v: i for i, v in enumerate(nodes)}
    Adj, trt, d, c = {}, {}, {}, {}

    # Project graph to UTM (meters)
    G_proj = ox.project_graph(G)

    # --- Prepare river geometries ---
    if not river_lines.empty:
        import geopandas as gpd
        if river_names and "name" in river_lines.columns:
            # Create regex pattern to match any of the river names (case-insensitive)
            pattern = "|".join([rf"{name}" for name in river_names])
            filtered_rivers = river_lines[river_lines["name"].str.contains(pattern, case=False, na=False)]
        else:
            filtered_rivers = river_lines

        if not filtered_rivers.empty:
            river_proj = filtered_rivers.to_crs(G_proj.graph['crs'])
            # Flatten geometries into a list for compute_edge_deadline
            river_geoms = []
            for geom in river_proj.geometry:
                if isinstance(geom, LineString):
                    river_geoms.append(geom)
                elif isinstance(geom, MultiLineString):
                    river_geoms.extend(list(geom.geoms))
        else:
            river_geoms = []
    else:
        river_geoms = []

    # --- Compute edge deadlines using the new function ---
    edge_to_river_pt = {}

    for u, v, key, data in G_proj.edges(keys=True, data=True):
        lanes = extract_lanes(data)
        speed_mps = extract_speed_kmh(data) / 3.6
        length = data.get("length", 10.0)
        travel_time = math.ceil(length / speed_mps)

        if mode == "river-based" and river_geoms:
            deadline, closest_river_point, closest_endpoint, distance_m = compute_edge_deadline(u, v, G_proj, river_geoms)
            edge_to_river_pt[(u, v)] = (closest_river_point, closest_endpoint, distance_m)
        else:
            deadline = int(2 * travel_time)
            edge_to_river_pt[(u, v)] = None

        # --- Rest of adjacency / travel time / deadline logic ---
        trt[(u, v)] = travel_time
        d[(u, v)] = deadline

        oneway = is_oneway(data)
        has_reverse = G_proj.has_edge(v, u)
        if not oneway and lanes <= 1 and has_reverse:
            Adj[(u, v)] = Adj[(v, u)] = 1
            if (v, u) in d:
                tmx = max(d[(u, v)], d[(v, u)])
                d[(u, v)] = d[(v, u)] = tmx
            else:
                d[(v, u)] = deadline
        else:
            Adj[(u, v)] = -1
            if has_reverse:
                Adj[(v, u)] = -1

    # --- Node Capacities ---
    for v in nodes:
        deg = G.degree[v]
        c[v] = max(1, int(deg))

    # --- Node distance to river for path generation ---
    node_dist_to_river = {}

    for node in nodes:
        node_point = G_proj.nodes[node]
        node_geom = Point(node_point['x'], node_point['y'])

        if river_geoms:
            # Compute minimal distance to any river geometry
            min_dist = float('inf')
            for line in river_geoms:
                _, q = nearest_points(node_geom, line)
                dist = node_geom.distance(q)
                if dist < min_dist:
                    min_dist = dist
            node_dist_to_river[node] = min_dist
        else:
            node_dist_to_river[node] = 0

    sorted_nodes = sorted(nodes, key=lambda n: node_dist_to_river[n])
    near_nodes = sorted_nodes[:int(0.2 * len(nodes))]

    result = {
        "G": G,
        "G_proj": G_proj,
        "nodes": nodes,
        "Adj": Adj,
        "trt": trt,
        "d": d,
        "c": c,
        "edge_to_river_pt": edge_to_river_pt,
        "node_dist_to_river": node_dist_to_river,
        "near_nodes": near_nodes,
        "river_geoms": river_geoms,
        "river_lines": river_lines,
    }

    # --- Save to file ---
    save_dir = os.path.join("osm-models", mode)
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, f"{city.replace(' ', '_')}.pkl")

    with open(save_path, "wb") as f:
        pickle.dump(result, f)

    print(f"Model saved to {save_path}")

    return result


#
##
###
####
#####
def create_osm_instance(
    idx: int,
    fp: float = 0.01,  # fraction of nodes -> number of paths
    fl: float = 0.1,   # fraction of network diameter -> max path length
    skip_path_computation = True,
    mode: str = "river-based",  # "default" or "river-based"
    from_file: bool = True
):
    import osmnx as ox
    import networkx as nx
    import numpy as np
    import random
    import math
    import matplotlib.pyplot as plt
    import matplotlib.cm as cm
    import matplotlib.colors as mcolors
    from shapely.geometry import Point, LineString, MultiLineString
    from shapely.ops import nearest_points

    city_data = get_small_german_river_city(idx)

    city = city_data["city"]
    river_names = city_data["river"]

    file_not_found = False
    if from_file:
        file_path = os.path.join("osm-models", mode, f"{city.replace(' ', '_')}.pkl")
        if not os.path.exists(file_path):
            print(f"No saved model found at {file_path}. Run construct_osm_model.")
            file_not_found = True
        else:
            with open(file_path, "rb") as f:
                model = pickle.load(f)
            print(f"Model loaded from {file_path}")
    if file_not_found or (not from_file):
        model = construct_osm_model(
            city=city,
            river_names=river_names,
            mode=mode
        )

    G = model["G"]
    G_proj = model["G_proj"]
    nodes = model["nodes"]
    Adj = model["Adj"]
    trt = model["trt"]
    d = model["d"]
    c = model["c"]
    edge_to_river_pt = model["edge_to_river_pt"]
    node_dist_to_river = model["node_dist_to_river"]
    near_nodes = model["near_nodes"]
    river_geoms = model["river_geoms"]
    river_lines = model["river_lines"]

    n = len(nodes)
    # --- Compute network diameter ---
    try:
        diameter = nx.diameter(G)
    except nx.NetworkXError:
        all_lengths = dict(nx.all_pairs_shortest_path_length(G))
        diameter = max(max(lengths.values()) for lengths in all_lengths.values())

    # --- Compute num_paths and max_path_len from fractions ---
    num_paths = max(1, math.ceil(fp * n))
    max_path_len = max(1, math.ceil(fl * diameter))

    #
    # --- Self-avoiding walks ---
    #
    def self_avoiding_walk(G, start_node, max_len, Adj):
        path = [start_node]
        visited = set(path)
        while len(path) < max_len:
            current = path[-1]
            valid_neighbors = [n for n in G.neighbors(current)
                               if n not in visited and ((current, n) in Adj and
                               (Adj[(current, n)] == -1 or (Adj[(current, n)] == 1 and Adj.get((n, current)) == 1)))]
            if not valid_neighbors:
                break
            next_node = random.choice(valid_neighbors)
            path.append(next_node)
            visited.add(next_node)
        return path if len(path) > 1 else None

    def self_avoiding_walk_away_from_river(G, start_node, max_len, Adj, node_dist_to_river):
        path = [start_node]
        visited = set(path)
        while len(path) < max_len:
            current = path[-1]
            current_dist = node_dist_to_river[current]
            neighbors = list(G.neighbors(current))
            random.shuffle(neighbors)
            valid_neighbors = [
                n for n in neighbors
                if n not in visited and (current, n) in Adj and
                (Adj[(current, n)] == -1 or (Adj[(current, n)] == 1 and Adj.get((n, current)) == 1))
            ]
            if not valid_neighbors:
                break
            valid_neighbors.sort(key=lambda n: node_dist_to_river[n] - current_dist, reverse=True)
            next_node = valid_neighbors[0] if random.random() < 0.8 else random.choice(valid_neighbors)
            path.append(next_node)
            visited.add(next_node)
        return path if len(path) > 1 else None

    # --- Generate paths ---
    Pset, Rel = [], {}
    if skip_path_computation:
        attempts, max_attempts = 0, 5 * num_paths
        while len(Pset) < num_paths and attempts < max_attempts:
            if mode == "river-based":
                start_node = random.choice(near_nodes)
                path = self_avoiding_walk_away_from_river(G, start_node, max_path_len, Adj, node_dist_to_river)
            else:
                start_node = random.choice(nodes)
                path = self_avoiding_walk(G, start_node, max_path_len, Adj)
            if path:
                pname = f'P{len(Pset)+1}'
                Rel[pname] = [(path[i], path[i+1]) for i in range(len(path)-1)]
                Pset.append(pname)
            attempts += 1

    return {
        'V': nodes,
        'Adj': Adj,
        'trt': trt,
        'c': c,
        'd': d,
        'Pset': Pset,
        'Rel': Rel
    }


#
##
###
####
#####
#
def get_zones():
    return ["0","A","B","C"], [250,500,1000]

def assign_zone(distance):
    zones, zdists = get_zones()

    for zone, limit in zip(zones, zdists):
        if distance <= limit:
            return zone
    return zones[-1]  # if distance exceeds all limits, return the last zone


def get_source_and_target_zones(target_zone: str):
    zones, zdists = get_zones()

    if target_zone not in zones or target_zone == "0":
        raise ValueError(f"No valid zone for target: {target_zone}")

    target_index = zones.index(target_zone)
    source_zones = zones[:target_index]  # zones before target
    target_zones = zones[target_index:]  # zones from target onward

    return source_zones, target_zones
#
##
###
def create_osm_instance_zone(
    idx: int,
    fp: float = 0.01,  # fraction of nodes -> number of paths
    target_zone = "A",
    mode: str = "river-based",  # "default" or "river-based"
    from_file: bool = False
):
    import osmnx as ox
    import networkx as nx
    import numpy as np
    import random
    import math
    import matplotlib.pyplot as plt
    import matplotlib.cm as cm
    import matplotlib.colors as mcolors
    from shapely.geometry import Point, LineString, MultiLineString
    from shapely.ops import nearest_points

    city_data = get_small_german_river_city(idx)

    city = city_data["city"]
    river_names = city_data["river"]

    file_not_found = False
    if from_file:
        file_path = os.path.join("osm-models", mode, f"{city.replace(' ', '_')}.pkl")
        if not os.path.exists(file_path):
            print(f"No saved model found at {file_path}. Run construct_osm_model.")
            file_not_found = True
        else:
            with open(file_path, "rb") as f:
                model = pickle.load(f)
            print(f"Model loaded from {file_path}")
    if file_not_found or (not from_file):
        model = construct_osm_model(
            city=city,
            river_names=river_names,
            mode=mode
        )

    G = model["G"]
    G_proj = model["G_proj"]
    nodes = model["nodes"]
    Adj = model["Adj"]
    trt = model["trt"]
    d = model["d"]
    c = model["c"]
    edge_to_river_pt = model["edge_to_river_pt"]
    node_dist_to_river = model["node_dist_to_river"]
    river_geoms = model["river_geoms"]
    river_lines = model["river_lines"]

    node_zones = {node: assign_zone(dist) for node, dist in node_dist_to_river.items()}

    source_zones, target_zones = get_source_and_target_zones(target_zone)

    source_nodes = [node for node, val in node_zones.items() if val in source_zones]
    target_nodes = [node for node, val in node_zones.items() if val in target_zones]

    # Compute num_paths
    n = len(nodes)
    num_paths = max(1, math.ceil(fp * len(source_nodes)))

    from shapely.geometry import Point
    import heapq

    # --- Generate paths based on closest 10% targets (geographic distance) ---
    Pset, Rel = [], {}
    attempts, max_attempts = 0, 5 * num_paths

    # Precompute projected coordinates
    node_coords = {node: (G_proj.nodes[node]['x'], G_proj.nodes[node]['y']) for node in G_proj.nodes}

    while len(Pset) < num_paths and attempts < max_attempts:
        # Step 1: pick a random source node
        v = random.choice(source_nodes)
        vx, vy = node_coords[v]

        # Step 2: compute Euclidean distances to all target nodes
        target_distances = []
        for w in target_nodes:
            wx, wy = node_coords[w]
            dist = ((vx - wx)**2 + (vy - wy)**2)**0.5
            target_distances.append((w, dist))

        # Step 3: select 10% closest targets
        k = max(1, len(target_nodes) // 10)  # at least 1 node
        closest_targets = heapq.nsmallest(k, target_distances, key=lambda x: x[1])

        # Step 4: randomly pick one target from closest 10%
        w = random.choice([t[0] for t in closest_targets])

        # Step 5: compute shortest path in graph
        try:
            path = nx.shortest_path(G, v, w, weight='length')
        except nx.NetworkXNoPath:
            attempts += 1
            continue  # skip if no path exists

        # Step 6: add path
        pname = f'P{len(Pset)+1}'
        Rel[pname] = [(path[i], path[i+1]) for i in range(len(path)-1)]
        Pset.append(pname)

        attempts += 1


    return {
        'V': nodes,
        'Adj': Adj,
        'trt': trt,
        'c': c,
        'd': d,
        'Pset': Pset,
        'Rel': Rel
    }



def get_small_german_river_city(index: int):
    cities = [
        # Top ten by % of threatened addresses (in this order), see
        # gdv.de/gdv/medien/medieninformationen/amtliche-zahlen-zeigen-mehr-als-300000-adressen-in-deutschland-sind-von-hochwasser-bedroht-168828
        {
            "city": "Gera, Germany",
            "inhabitants": 95600,
            "river": ["White Elster", "Weiße Elster"]
        },
        {
            "city": "Koblenz, Germany",
            "inhabitants": 115000,
            "river": ["Rhine", "Moselle", "Rhein", "Mosel"]
        },
        {
            "city": "Zell (Mosel), Germany",
            "inhabitants": 4300,
            "river": ["Moselle", "Mosel"]
        },
        {
            "city": "Trier, Germany",
            "inhabitants": 110000,
            "river": ["Moselle", "Mosel"]
        },
        {
            "city": "Kitzingen, Germany",
            "inhabitants": 21000,
            "river": ["Main"]
        },
        {
            "city": "Ahrweiler, Germany",
            "inhabitants": 7500,
            "river": ["Ahr"]
        },
        {
            "city": "Hildburghausen, Germany",
            "inhabitants": 11632,
            "river": ["Werra"]
        },
        {
            "city": "Deggendorf, Germany",
            "inhabitants": 35044,
            "river": ["Danube", "Donau"]
        },
        {
            "city": "Kronach, Germany",
            "inhabitants": 16622,
            "river": ["Haßlach", "Kronach", "Rodach"] #
        },
        {
            "city": "Rastatt, Germany",
            "inhabitants": 51000,
            "river": ["Murg"]
        },
        #
        # Further citites
        #
        {
            "city": "Mylau, Germany",
            "inhabitants": 2600,
            "river": "Göltzsch"
        },
        {
            "city": "Heimbach, Germany",
            "inhabitants": 1100,
            "river": "Rur"
        },
        {
            "city": "Großheppach, Germany",
            "inhabitants": 4500,
            "river": "Rems"
        },
        {
            "city": "Laufenburg, Germany",
            "inhabitants": 4300,
            "river": "Rhine"
        },
        {
            "city": "Beilstein, Germany",
            "inhabitants": 2000,
            "river": "Moselle"
        },
        {
            "city": "Assmannshausen, Germany",
            "inhabitants": 1600,
            "river": "Rhine"
        },
        {
            "city": "Elstra, Germany",
            "inhabitants": 2000,
            "river": "Schwarze Elster"
        },
        {
            "city": "Bestwig, Germany",
            "inhabitants": 5000,
            "river": "Ruhr"
        }
    ]

    if 0 <= index < len(cities):
        return cities[index]
    else:
        raise IndexError(f"Index out of range (0 to {len(cities) - 1})")



def add_instance(idx = 9, p=20, l=10, z="A", r=0, mode="river-based", concept="diameter"):

    from instance import Instance
    from ilp import ILPSolver

    def tdr(a: float):
        return f"{int(a*100):03d}"

    if mode not in ["default","river-based"]:
        mode = "default"

    city_data = get_small_german_river_city(idx)

    if concept == "diameter":
        instance = create_osm_instance(
            idx = idx,
            fp=p,
            fl=l,
            visualize="pdf", #"false",
            mode = mode
        )
        instance_id = f"osm/{mode}/raw/I_{idx}_{tdr(p)}_{tdr(l)}-{r}"
    if concept == "zone":
        instance = create_osm_instance_zone(
            idx = idx,
            fp=p,
            target_zone=z,
            mode = mode
        )
        instance_id = f"osm/{mode}/raw/I_{idx}_{tdr(p)}_{z}-{r}"


    Ix = Instance(**instance)
    Ix.set_instance_id(instance_id)
    Ix.write_to_file()
    print(f"Instance saved as {instance_id}.json")



if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--idx", type=int, required=True, help="Index of the city >=0")
    parser.add_argument("--p", type=float, required=True, help="Number of paths")
    parser.add_argument("--l", type=float, default=None, required=False, help="Target length (enables concept 'diameter')")
    parser.add_argument("--z", type=str, default=None, required=False, help="Zone (0,A,B,C)")
    parser.add_argument("--r", type=int, required=True, help="Instance ID suffix index")
    parser.add_argument("--mode", type=str, default="river-based", help="Mode of flood simulation ('default' versus 'river-based')")
    args = parser.parse_args()

    add_instance(idx=args.idx, p=args.p, l=args.l, z=args.z, r=args.r, mode=args.mode,
                     concept="diameter" if (args.l is not None) else "zone")

