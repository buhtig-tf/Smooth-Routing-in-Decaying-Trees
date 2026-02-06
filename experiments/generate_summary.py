import csv
import argparse
import statistics
import pandas as pd
import numpy as np
from io import StringIO
from collections import OrderedDict
from collections import defaultdict
from tabulate import tabulate
import os
import pickle
import networkx as nx
import json
# Mapping city index to metadata
from osm_instance_creator import get_small_german_river_city
# -------------------------------------


def _to_array(x):
    """Convert dict, list, or array to a flat numpy array of values."""
    if isinstance(x, dict):
        return np.array(list(x.values()), dtype=float)
    return np.array(x, dtype=float)


def generate_latex_table(folder="osm-models/river-based/",
                         reduced = False
                         ):
    """
    Generate and save a compact LaTeX table summarizing graph statistics.

    Columns:
        - Vertices
        - Single/Bidir/Undir edges (absolute and %)
        - Δ (max number of unique neighbors)
        - d, trt, c as [min, mean, max]
    """
    rows = []

    for file in sorted(os.listdir(folder)):
        if not file.endswith(".pkl"):
            continue

        # Clean up city name
        city_name = file.replace(".pkl", "").replace("_", " ").replace(", Germany", "")
        target = file.replace(".pkl", "").replace("_", " ")

        from osm_instance_creator import get_zones, assign_zone, get_source_and_target_zones, get_small_german_river_city

        index = next((i for i in range(10) if get_small_german_river_city(i)["city"] == target), None)

        if index is None or (reduced and index > 4):
            continue

        with open(os.path.join(folder, file), "rb") as f:
            model = pickle.load(f)

        G = model["G"]
        nodes = model["nodes"]
        Adj = model["Adj"]
        d = _to_array(model["d"])
        trt = _to_array(model["trt"])
        c = _to_array(model["c"])
        node_dist_to_river = model["node_dist_to_river"]

        node_zones = {node: assign_zone(dist) for node, dist in node_dist_to_river.items()}
        zones, zdists = get_zones()
        num_nodes_per_zone = {}
        # Vertices


        num_nodes_per_zone = {zone: len([node for node in node_zones.keys() if node_zones[node] == zone]) for zone in zones}

        num_vertices = f"{len(nodes)}"
        distr_vertices = f"({num_nodes_per_zone['0']}, {num_nodes_per_zone['A']}, {num_nodes_per_zone['B']})"

        # Edge classification
        single_arcs = 0
        bidirectional_arcs = 0
        undirected_edges = 0
        visited_pairs = set()

        for u, v in G.edges():
            if (v, u) in visited_pairs:
                continue
            visited_pairs.add((u, v))
            visited_pairs.add((v, u))

            uv_val = Adj.get((u, v))
            vu_val = Adj.get((v, u))

            if uv_val == -1 and vu_val == -1:
                bidirectional_arcs += 1
            elif uv_val == 1 and vu_val == 1:
                undirected_edges += 1
            else:
                single_arcs += 1

        total_edges = single_arcs + bidirectional_arcs + undirected_edges

        def fmt_conn(count):
            perc = (count / total_edges * 100) if total_edges > 0 else 0
            return f"{perc:.1f}\\%"

        # Maximum unique neighbors (Δ)
        delta = max(len(set(G.neighbors(node))) for node in G.nodes())

        try:
            diameter = nx.diameter(G)
        except nx.NetworkXError:
            all_lengths = dict(nx.all_pairs_shortest_path_length(G))
            diameter = max(max(lengths.values()) for lengths in all_lengths.values())

        # Format stats for d, trt, c
        def fmt_stats(arr):
            return f"{{\\footnotesize [{arr.min():.1f}, {arr.max():.1f}]}} {arr.mean():.1f}"

        num_edges = f"{total_edges}"
        distr_edges = f"({fmt_conn(single_arcs)}, {fmt_conn(bidirectional_arcs)}, {fmt_conn(undirected_edges)})"
        rows.append([
            city_name,
            num_vertices,
            distr_vertices,
            num_edges,
            distr_edges,
            diameter,
            fmt_stats(trt),
            fmt_stats(d),
            fmt_stats(c)
        ])

    # Build LaTeX table
    header = (
        "\\begin{tabular}{l r l r l r r r r r}\n"
        "\\toprule\n"
        "City & \\multicolumn{2}{l}{\\# Vertices (0, A, B)} & \\multicolumn{2}{l}{\\# Connections (O, T, U)} & diam & $\\trt$ & $d$ & $c$ \\\\\n"
        "\\midrule\n"
    )

    body = ""
    for row in rows:
        body += (
            f"{row[0]} & {row[1]} & {row[2]} & {row[3]} & {row[4]} & "
            f"{row[5]} & {row[6]} & {row[7]} & {row[8]} \\\\\n"
        )

    footer = "\\bottomrule\n\\end{tabular}"
    latex_table = header + body + footer

    output_file = "summaries/osm/river-based/graph_summary_table-reduced.tex" if reduced else "summaries/osm/river-based/graph_summary_table.tex"

    # Ensure output folder exists
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, "w") as tex_file:
        tex_file.write(latex_table)

    print(f"LaTeX table saved to {output_file}")
    return latex_table



def build_latex_table(base_dir="results/osm/river-based/raw",
                      include_dl=False,
                      reduced = False):

    # Collect results
    the_range = set()
    results = {}
    for fname in os.listdir(base_dir):
        if not fname.endswith(".json"):
            continue

        # Parse file info: I_<cityIndex>_<param>_<letter>-<subIndex>_solver.json
        parts = fname.split("_")
        if len(parts) < 4:
            continue

        city_idx = int(parts[1])

        if reduced and city_idx > 4:
            continue

        the_range.add(city_idx)
        param = float(parts[2]) / 100.0  # e.g. 010 -> 0.10
        letter = parts[3].split("-")[0]  # A, B, or C

        #if not (param == 0.20 and letter == "A"):
        with open(os.path.join(base_dir, fname), "r") as f:
            data = json.load(f)

        mean_time = float(np.mean(data["time"]))

        key = (city_idx, letter, param)
        if key not in results:
            results[key] = {"time": []}
        results[key]["time"].append(mean_time)

    # Aggregate statistics
    stats = {}
    for (city, letter, param), values in results.items():
        stats.setdefault(city, {}).setdefault(letter, {}).setdefault(param, {})
        arr = np.array(values["time"])
        stats[city][letter][param] = [
            np.min(arr),
            np.median(arr),
            np.mean(arr),
            np.max(arr),
        ]

    # Collect all letters and params to define consistent header
    letters = sorted({ltr for (_, ltr, _) in results.keys()})
    params = {}
    for _, ltr, prm in results.keys():
        params.setdefault(ltr, set()).add(prm)
    for ltr in params:
        params[ltr] = sorted(params[ltr])

    # Build LaTeX table
    colspec = "l"
    for ltr in letters:
        for i, prm in enumerate(params[ltr]):
            if i in [0,3,5]:
                colspec += "r"
            else:
                colspec += "r"

    # first header row: letters spanning their params
    first_header_parts = ["City"]
    for ltr in letters:
        for prm in params[ltr]:
            #second_header_parts.append(str(prm))
            if ltr in ['A','C']:
                first_header_parts.append(f"\\cellcolor{{gray!10}}({prm}, {ltr})")
            else:
                first_header_parts.append(f"\\cellcolor{{gray!20}}({prm}, {ltr})")

    latex = "\\begin{tabular}{" + colspec + "}\\toprule\n"
    latex += " & ".join(first_header_parts) + " \\\\ \\midrule\n" #

    # Sort cities lexicographically
    city_names = {i: get_small_german_river_city(i)["city"] for i in the_range}
    sorted_cities = sorted(city_names.items(), key=lambda x: x[1])

    # Rows per city
    for city, city_name in sorted_cities:
        row_parts = [city_name.replace(", Germany", "")]
        for ltr in letters:
            for prm in params[ltr]:
                if ltr in stats.get(city, {}) and prm in stats[city][ltr]:
                    vals = stats[city][ltr][prm]
                    row_parts.append(f"{{\\footnotesize [{vals[0]:.2f}, {vals[3]:.2f}]}} {vals[2]:.2f}")
                else:
                    row_parts.append(" ")
        latex += " & ".join(row_parts) + " \\\\ \n"

    latex += "\\bottomrule\\end{tabular}"

    out_file = "summaries/osm/river-based/raw/results.tex" if not reduced else "summaries/osm/river-based/raw/results-reduced.tex"

    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    with open(out_file, "w") as f:
        f.write(latex)



def compare_solver_distribution():
    categories = {
        "star": "results/star/all/raw",
        "path": "results/path/all/raw",
        "osm": "results/osm/river-based/raw"
    }

    solver_counts = {cat: {'indic': 0, 'bigM': 0} for cat in categories.keys()}

    for cat, folder in categories.items():
        if not os.path.exists(folder):
            continue
        files = [f for f in os.listdir(folder) if f.endswith('.json')]

        instances = {}
        for f in files:
            with open(os.path.join(folder, f)) as fh:
                data = json.load(fh)
            base_id = data["instance_id"]
            solver = data["solver"]

            if base_id not in instances:
                instances[base_id] = set()
            if solver != 'ilp-relax':
                instances[base_id].add(solver)

        for solvers in instances.values():
            if 'ilp-indic' in solvers:
                solver_counts[cat]['indic'] += 1
            if 'ilp-bigM' in solvers:
                solver_counts[cat]['bigM'] += 1

    # Compute percentages
    percentages = {}
    for cat, counts in solver_counts.items():
        total = counts['indic'] + counts['bigM']
        if total > 0:
            percentages[cat] = {
                'indic': 100 * counts['indic'] / total,
                'bigM': 100 * counts['bigM'] / total
            }
        else:
            percentages[cat] = {'indic': 0, 'bigM': 0}

    # Create LaTeX table
    os.makedirs('summaries', exist_ok=True)
    with open('summaries/solver-compare.tex', 'w') as f:
        f.write('\\begin{tabular}{lcc}\n')
        f.write('Category & ilp-indic (\%) & ilp-bigM (\%)\\\\n')
        f.write('\\hline\n')
        for cat in categories.keys():
            f.write(f'{cat} & {percentages[cat]["indic"]:.1f} & {percentages[cat]["bigM"]:.1f}\\\\\n')
        f.write('\\end{tabular}\n')

    return percentages



def compare_solver_distribution_star_path():
    categories = {
        "star": "results/star/all/raw",
        "path": "results/path/all/raw"
    }

    # nested dict: category -> n -> solver counts
    solver_counts = {cat: defaultdict(lambda: {'indic': 0, 'bigM': 0}) for cat in categories.keys()}

    for cat, folder in categories.items():
        if not os.path.exists(folder):
            continue
        files = [f for f in os.listdir(folder) if f.endswith('.json')]

        # Track solvers per instance (avoid double counting)
        instances = defaultdict(lambda: defaultdict(set))
        # structure: instances[n][base_id] = set of solvers

        for f in files:
            with open(os.path.join(folder, f)) as fh:
                data = json.load(fh)
            base_id = data["instance_id"]
            solver = data["solver"]

            # extract n from filename (after 'I_' until next '_')
            try:
                #n = int(f.split("_")[1])
                n = int(f.split("_")[2])
            except (IndexError, ValueError):
                continue  # skip malformed filenames

            if solver != 'ilp-relax':
                instances[n][base_id].add(solver)

        # Aggregate counts
        for n, inst_dict in instances.items():
            for solvers in inst_dict.values():
                if 'ilp-indic' in solvers:
                    solver_counts[cat][n]['indic'] += 1
                if 'ilp-bigM' in solvers:
                    solver_counts[cat][n]['bigM'] += 1

    # Compute percentages per n
    percentages = {cat: {} for cat in categories.keys()}
    all_ns = set()
    for cat, n_dict in solver_counts.items():
        for n, counts in n_dict.items():
            all_ns.add(n)
            total = counts['indic'] + counts['bigM']
            if total > 0:
                percentages[cat][n] = {
                    'indic': 100 * counts['indic'] / total,
                    'bigM': 100 * counts['bigM'] / total
                }
            else:
                percentages[cat][n] = {'indic': 0, 'bigM': 0}

    # Create one combined LaTeX table
    os.makedirs('summaries', exist_ok=True)
    with open('summaries/solver-compare-star-path.tex', 'w') as f:
        # Header row
        f.write('\\begin{tabular}{l' + 'cc' * len(sorted(all_ns)) + '}\n')
        f.write('Category ')
        for n in sorted(all_ns):
            f.write(f' & \\multicolumn{{2}}{{c}}{{n={n}}}')
        f.write('\\\\\n')
        # Sub-header
        f.write(' ')
        for _ in sorted(all_ns):
            f.write(' & ilp-indic (\\%) & ilp-bigM (\\%)')
        f.write('\\\\\n')
        f.write('\\hline\n')

        # Rows
        for cat in categories.keys():
            f.write(cat)
            for n in sorted(all_ns):
                vals = percentages[cat].get(n, {'indic': 0, 'bigM': 0})
                f.write(f' & {vals["indic"]:.1f} & {vals["bigM"]:.1f}')
            f.write('\\\\\n')

        f.write('\\end{tabular}\n')

    return percentages


def compare_solver_distribution_osm():
    category = "osm"
    folder = "results/osm/river-based/raw"

    solver_counts = defaultdict(lambda: {'indic': 0, 'bigM': 0})  # key = letter A/B/C

    if os.path.exists(folder):
        files = [f for f in os.listdir(folder) if f.endswith('.json')]

        # Track solvers per instance (avoid double counting)
        instances = defaultdict(lambda: defaultdict(set))
        # instances[letter][base_id] = set of solvers

        for f in files:
            with open(os.path.join(folder, f)) as fh:
                data = json.load(fh)
            base_id = data["instance_id"]
            solver = data["solver"]

            # Extract the letter (A/B/C) from filename
            try:
                # example: I_9_030_A-6_ilp-indic.json
                letter = f.split("_")[2]  # third token after I_9_030_A
                letter = letter.split("-")[0]  # strip off "-6" if present
            except (IndexError, ValueError):
                continue

            if solver != 'ilp-relax':
                instances[letter][base_id].add(solver)

        # Aggregate counts
        for letter, inst_dict in instances.items():
            for solvers in inst_dict.values():
                if 'ilp-indic' in solvers:
                    solver_counts[letter]['indic'] += 1
                if 'ilp-bigM' in solvers:
                    solver_counts[letter]['bigM'] += 1

    # Compute percentages per letter
    percentages = {}
    for letter, counts in solver_counts.items():
        total = counts['indic'] + counts['bigM']
        if total > 0:
            percentages[letter] = {
                'indic': 100 * counts['indic'] / total,
                'bigM': 100 * counts['bigM'] / total
            }
        else:
            percentages[letter] = {'indic': 0, 'bigM': 0}

    # Create LaTeX table
    letters = sorted(percentages.keys())
    os.makedirs('summaries', exist_ok=True)
    with open('summaries/solver-compare-osm.tex', 'w') as f:
        # Header
        f.write('\\begin{tabular}{l' + 'cc' * len(letters) + '}\n')
        f.write('Category ')
        for letter in letters:
            f.write(f' & \\multicolumn{{2}}{{c}}{{{letter}}}')
        f.write('\\\\\n')
        # Sub-header
        f.write(' ')
        for _ in letters:
            f.write(' & ilp-indic (\\%) & ilp-bigM (\\%)')
        f.write('\\\\\n')
        f.write('\\hline\n')

        # Single row for osm
        f.write(category)
        for letter in letters:
            vals = percentages.get(letter, {'indic': 0, 'bigM': 0})
            f.write(f' & {vals["indic"]:.1f} & {vals["bigM"]:.1f}')
        f.write('\\\\\n')

        f.write('\\end{tabular}\n')

    return percentages


def compare_solver_distribution_grouped():
    categories = {
        "star": "results/star/all/raw",
        "path": "results/path/all/raw",
        "osm": "results/osm/river-based/raw"
    }

    groups = [("8", "A"), ("12", "B"), ("16", "C")]
    valid_ns = {int(n) for n, _ in groups}
    valid_letters = {letter for _, letter in groups}

    seen = {cat: defaultdict(lambda: defaultdict(set)) for cat in categories.keys()}

    for cat, folder in categories.items():
        if not os.path.exists(folder):
            continue
        for fname in os.listdir(folder):
            if not fname.endswith(".json"):
                continue

            try:
                with open(os.path.join(folder, fname)) as fh:
                    data = json.load(fh)
            except Exception:
                continue

            instance_id = data.get("instance_id")
            solver = data.get("solver")
            if instance_id is None or solver is None:
                continue
            if solver == "ilp-relax":
                continue

            group_key = None
            tokens = fname.split("_")

            if cat in ("star", "path"):
                # star/path group = integer n
                if len(tokens) > 1:
                    try:
                        n_int = int(tokens[1])
                        if n_int in valid_ns:
                            group_key = str(n_int)
                    except ValueError:
                        pass
            else:  # osm
                if len(tokens) > 3:
                    raw = tokens[3]  # e.g. "A-6"
                    letter = raw.split("-")[0].upper()
                    if letter in valid_letters:
                        group_key = letter

            if group_key is None:
                continue

            seen[cat][group_key][instance_id].add(solver)

    # Convert seen -> counts
    counts = {cat: defaultdict(lambda: {"indic": 0, "bigM": 0}) for cat in categories.keys()}
    for cat, gmap in seen.items():
        for gk, instmap in gmap.items():
            for inst_id, solvers in instmap.items():
                if "ilp-indic" in solvers:
                    counts[cat][gk]["indic"] += 1
                if "ilp-bigM" in solvers:
                    counts[cat][gk]["bigM"] += 1

    # Percentages
    percentages = {cat: {} for cat in categories.keys()}
    for cat, gmap in counts.items():
        for gk, c in gmap.items():
            total = c["indic"] + c["bigM"]
            if total > 0:
                percentages[cat][gk] = {
                    "indic": 100.0 * c["indic"] / total,
                    "bigM": 100.0 * c["bigM"] / total,
                }
            else:
                percentages[cat][gk] = {"indic": 0.0, "bigM": 0.0}

    # Write LaTeX table
    os.makedirs("summaries", exist_ok=True)
    outpath = "summaries/solver-compare-grouped.tex"
    with open(outpath, "w") as f:
        f.write("\\begin{tabular}{l" + "cc" * len(groups) + "}\n")
        f.write("Category ")
        for n, letter in groups:
            f.write(f" & \\multicolumn{{2}}{{c}}{{n={n}/{letter}}}")
        f.write("\\\\\n")
        f.write(" ")
        for _ in groups:
            f.write(" & ilp-indic (\\%) & ilp-bigM (\\%)")
        f.write("\\\\\n")
        f.write("\\hline\n")

        for cat in ("star", "path", "osm"):
            f.write(cat)
            for n, letter in groups:
                key = n if cat in ("star", "path") else letter
                if key in percentages[cat]:
                    vals = percentages[cat][key]
                    f.write(f" & {vals['indic']:.1f} & {vals['bigM']:.1f}")
                else:
                    f.write(" & -- & --")
            f.write("\\\\\n")

        f.write("\\end{tabular}\n")

    return {"percentages": percentages, "latex_file": outpath}


def generate_ratio_table_multilevel():
    """
    Generate LaTeX table with three-level headers:
    Top: time / d*, second: n=8/A etc, third: mean | std | median
    """
    categories = {
        "star": "results/star/all/raw",
        "path": "results/path/all/raw",
        "osm": "results/osm/river-based/raw"
    }

    groups = [("8", "A"), ("12", "B"), ("16", "C")]
    valid_ns = {int(n) for n, _ in groups}
    valid_letters = {letter for _, letter in groups}

    # ratios[cat][group_key][goal] = list of ratios
    ratios = {cat: defaultdict(lambda: {"time": [], "dl": []}) for cat in categories}

    for cat, folder in categories.items():
        if not os.path.exists(folder):
            continue
        files = [f for f in os.listdir(folder) if f.endswith(".json")]

        instances = defaultdict(dict)
        for f in files:
            try:
                with open(os.path.join(folder, f)) as fh:
                    data = json.load(fh)
            except Exception:
                continue

            base_id = data.get("instance_id")
            solver = data.get("solver")
            if base_id is None or solver is None:
                continue

            avg_time = np.mean(data["time"])
            dl_val = data["values"]["dl"]
            instances[base_id][solver] = {"time": avg_time, "dl": dl_val}

        for iid, solvers in instances.items():
            if "ilp-relax" in solvers:
                exact_solver = [s for s in solvers if s != "ilp-relax"]
                if len(exact_solver) != 1:
                    continue
                exact_solver = exact_solver[0]

                # assign to group key
                group_key = None
                tokens = iid.split("_")

                if cat in ("star", "path"):
                    if len(tokens) > 1:
                        try:
                            n_int = int(tokens[1])
                            if n_int in valid_ns:
                                group_key = str(n_int)
                        except ValueError:
                            pass
                else:  # osm
                    if len(tokens) > 3:
                        raw = tokens[3]
                        letter = raw.split("-")[0].upper()
                        if letter in valid_letters:
                            group_key = letter

                if group_key is None:
                    continue

                relax_time = solvers["ilp-relax"]["time"]
                exact_time = solvers[exact_solver]["time"]
                if exact_time > 0:
                    ratios[cat][group_key]["time"].append(relax_time / exact_time)

                relax_dl = solvers["ilp-relax"]["dl"]
                exact_dl = solvers[exact_solver]["dl"]
                if exact_dl > 0:
                    ratios[cat][group_key]["dl"].append(relax_dl / exact_dl)

    # LaTeX table
    os.makedirs("summaries", exist_ok=True)
    outpath = "summaries/relaxed-stats-multilevel.tex"
    with open(outpath, "w") as f:
        ncols = len(groups) * 3  # 3 subcolumns per group
        f.write("\\begin{tabular}{l" + "r" * ncols * 2 + "}\n")  # *2 for time and dl

        # Top header: time / d*
        f.write("Category ")
        for goal in ["time", "$d^*$"]:
            f.write(f"& \\multicolumn{{{ncols}}}{{c}}{{{goal}}} ")
        f.write("\\\\\n")

        # Second header: group labels
        f.write(" ")
        for _ in ["time", "$d^*$"]:
            for n, letter in groups:
                f.write(f"& \\multicolumn{{3}}{{c}}{{n={n}/{letter}}} ")
        f.write("\\\\\n")

        # Third header: mean | std | median
        f.write(" ")
        for _ in ["time", "$d^*$"]:
            for _ in groups:
                f.write("& mean & std & median ")
        f.write("\\\\\n")
        f.write("\\hline\n")

        # Rows
        for cat in ("star", "path", "osm"):
            f.write(cat)
            for goal in ["time", "dl"]:
                for n, letter in groups:
                    key = n if cat in ("star", "path") else letter
                    data = ratios[cat][key][goal] if key in ratios[cat] else []
                    if len(data) > 0:
                        f.write(
                            f" & {{\\footnotesize [{np.min(data):.3f}, {np.max(data):.3f}]}} {np.mean(data):.3f}"
                            f" & {np.std(data):.3f}"
                            f" & {np.median(data):.3f}"
                        )
                    else:
                        f.write("& -- & -- & --")
            f.write("\\\\\n")

        f.write("\\end{tabular}\n")

    return {"ratios": ratios, "latex_file": outpath}


def main():
    generate_latex_table()
    generate_latex_table(reduced = True)
    build_latex_table()
    build_latex_table(reduced = True)
    compare_solver_distribution_star_path()
    compare_solver_distribution_osm()
    compare_solver_distribution_grouped()
    generate_ratio_table_multilevel()

# -------------------------------------------
# -------------------------------------------
# -------------------------------------------

if __name__ == "__main__":
    main()
