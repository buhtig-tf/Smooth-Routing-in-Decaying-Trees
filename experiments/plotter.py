import argparse
import csv
import json
import os
import re
from collections import Counter, defaultdict, OrderedDict
from pathlib import Path
from statistics import mean, median
#
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.lines as mlines
from matplotlib.ticker import MaxNLocator
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
import seaborn as sns
#
from sesolution import SESolution
from instance import Instance


def plot_solution_times(results_folder,
                        save_file=None):
    star = True if "star" in results_folder else False
    results_folder = Path(results_folder)
    json_files = list(results_folder.glob("I_*.json"))

    if not json_files:
        print("No JSON files found.")
        return

    # Correct pattern for filenames like: I_10_050_000_025-1.json (star) or I_10_050_000_025_010-1.json (path)
    if star:
        pattern = re.compile(r"I_(\d+)_(\d+)_(\d+)_(\d+)-\d+")
    else:
        pattern = re.compile(r"I_(\d+)_(\d+)_(\d+)_(\d+)_(\d+)-\d+")

    records = []

    for f in json_files:
        m = pattern.match(f.stem)
        if not m:
            print(f"Skipping unmatched file: {f.name}")
            continue

        n = int(m.group(1))
        p = int(m.group(2)) / 100  # e.g., 050 -> 0.5
        c = int(m.group(3)) / 100
        d = int(m.group(4)) / 100
        if not star:
            l = int(m.group(5)) / 100

        # Load JSON
        try:
            sesol = SESolution.from_json(f)
            # Get the mean time
            time, _, _ = sesol.time_stats()
            if time is None:
                continue
        except Exception as e:
            print(f"Failed to load {f.name}: {e}")
            continue

        records.append({
            "n": n,
            "p": p,
            "c": c,
            "d": d,
            "time": time
        })

    if not records:
        print("No valid solution JSONs found.")
        return

    df = pd.DataFrame(records)

    # Add small jitter to c and d to avoid overlapping points
    np.random.seed(42)
    df["c_jitter"] = df["c"] + np.random.uniform(-0.005, 0.005, size=len(df))
    df["d_jitter"] = df["d"] + np.random.uniform(-0.005, 0.005, size=len(df))

    sns.set(style="whitegrid")
    plt.figure(figsize=(12, 7))

    scatter = sns.scatterplot(
        data=df,
        x="c_jitter",
        y="time",
        hue="n",
        size="p",
        style="d",
        palette="viridis",
        sizes=(50, 300),
        alpha=0.8,
        edgecolor="k"
    )

    plt.title("Solve Time vs Capacity Parameter")
    plt.xlabel("Capacity (c)")
    plt.ylabel("Solve Time (s)")
    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.tight_layout()

    if save_file:
        plt.savefig(save_file)
        print(f"Plot saved to {save_file}")
    else:
        plt.show()


"""
    Plot mean solution times for parameters p, c, d, and l across multiple JSON instances.

    Args:
        folder (str): Path to folder containing JSON files.
        show (bool): Whether to display the plot interactively.
        save_path (str | None): If provided, saves the plot to this file.

    Returns:
        dict: Aggregated mean times {param: {value: mean_time}}
    """
def plot_mean_times(folder,
                    show=False,
                    save_path=None,
                    use_median=False):
    ##
    the_fontsize = 34
    # Regex to match both "star" and "path" patterns
    pattern = re.compile(r"^I_(\d+)_(\d+)_(\d+)_(\d+)(?:_(\d+))?-\d+_(ilp-bigM|ilp-indic)\.json$")

    # Store raw times grouped by param values
    grouped = {"p": {}, "c": {}, "d": {}, "l": {}}

    for fname in os.listdir(folder):
        if not fname.endswith(".json"):
            continue
        match = pattern.match(fname)
        if not match:
            continue

        # Extract parameter values
        n, p, c, d, l, tag = match.groups()
        p, c, d = [int(x)/100 for x in (p, c, d)]
        l = int(l)/100 if l else None

        # Load solution and get time
        filepath = os.path.join(folder, fname)
        sesol = SESolution.from_json(filepath)
        time, _, _ = sesol.time_stats()

        # Group time by param
        for param, val in {"p": p, "c": c, "d": d, "l": l}.items():
            if val is None:  # Skip l for "star" files
                continue
            grouped[param].setdefault(val, []).append(time)

    ## Compute means
    agg_func = median if use_median else mean
    means = {param: {v: agg_func(times) for v, times in vals.items()}
             for param, vals in grouped.items()}
    param_markers = {"p": "o", "c": "s", "d": "^", "l": "D"}

    # Plotting
    plt.rcParams.update({
        "text.usetex": True,
        "font.family": "serif",
        "font.serif": ["Computer Modern"],
        "axes.unicode_minus": False
    })
    plt.figure(figsize=(8, 6))
    for param, values in means.items():
        if not values:
            continue
        xs = sorted(values.keys())
        ys = [values[x] for x in xs]
        plt.plot(xs, ys, marker=param_markers[param], label=fr"${param}^*$")
        plt.tick_params(direction='in', labelsize=0.8*the_fontsize)


    plt.xlabel("Parameter Value", fontsize=1*the_fontsize)
    agg_text = "Median" if use_median else "Mean"
    plt.ylabel(f"{agg_text} Time", fontsize=1*the_fontsize)
    #
    plt.grid(
        True,
        color='gray',       # light gray
        linestyle='-',
        linewidth=0.5,
        alpha=0.3
    )
    plt.legend(fontsize=0.9*the_fontsize,
            handlelength=0.5,
            markerscale=2.0,
            loc="upper center",
            #
            labelspacing=0.2,     # default is 0.5
            handletextpad=0.25,    # default is 0.8
            borderaxespad=0.2,    # default is 0.5
            borderpad=0.3,
            columnspacing=0.55,
            ncol=4
            )

    if use_median:
        import matplotlib.ticker as mticker

        # After you plot everything, before saving/showing:

        ax = plt.gca()  # get current axis

        # Force scientific notation on y-axis with 10^-2
        formatter = mticker.ScalarFormatter(useMathText=True)
        formatter.set_powerlimits((-2, -2))  # force factor 10^-2
        ax.yaxis.set_major_formatter(formatter)

        # This ensures ticks like 0.02, 0.04... become 2, 4...
        ax.ticklabel_format(axis='y', style='sci', scilimits=(-2, -2), useMathText=True)

        # Hide the default offset text that Matplotlib places outside the axes
        ax.yaxis.offsetText.set_visible(False)

        # Put our own "×10⁻²" inside the plot, top-left corner (axes coordinates: (0,0)=bottom-left, (1,1)=top-right)
        ax.text(
            0.02, 0.97, r"$\times 10^{-2}$",
            transform=ax.transAxes,
            fontsize=0.8 * the_fontsize,
            va="top", ha="left",
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.6)  # optional: small white background to improve contrast
        )


    if not save_path:
        stat_type = "median" if use_median else "mean"
        save_path = f"plots/{folder.split('/',1)[1]}{stat_type}_times.pdf"
    # Save or show
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
    if show:
        plt.show()
    plt.close()

    return means




def plot_mean_of_medians(folder, show=False, save_path=None):
    """
    Compute for each param value:
        - median across runs of each instance I_...-x, x=0..9
        - mean across all medians of instances
    Then plot results.
    """
    the_fontsize = 34
    # Regex to match both "star" and "path" patterns
    pattern = re.compile(r"^I_(\d+)_(\d+)_(\d+)_(\d+)(?:_(\d+))?-(\d+)_(ilp-bigM|ilp-indic)\.json$")

    # Store raw times grouped by param values, keyed by instance ID (before -x)
    grouped = {"p": defaultdict(lambda: defaultdict(list)),
               "c": defaultdict(lambda: defaultdict(list)),
               "d": defaultdict(lambda: defaultdict(list)),
               "l": defaultdict(lambda: defaultdict(list))}

    for fname in os.listdir(folder):
        if not fname.endswith(".json"):
            continue
        match = pattern.match(fname)
        if not match:
            continue

        # Extract parameter values
        n, p, c, d, l, run_id, tag = match.groups()
        p, c, d = [int(x)/100 for x in (p, c, d)]
        l = int(l)/100 if l else None

        # Instance identifier (ignoring run id -x)
        instance_id = f"I_{n}_{int(p*100)}_{int(c*100)}_{int(d*100)}"
        if l is not None:
            instance_id += f"_{int(l*100)}"

        filepath = os.path.join(folder, fname)
        sesol = SESolution.from_json(filepath)
        time, _, _ = sesol.time_stats()

        # Group by param -> param value -> instance_id -> list of times
        for param, val in {"p": p, "c": c, "d": d, "l": l}.items():
            if val is None:  # Skip l for "star" files
                continue
            grouped[param][val][instance_id].append(time)

    # Now compute: median over runs per instance, then mean across instances
    means_of_medians = {}
    for param, values in grouped.items():
        means_of_medians[param] = {}
        for v, inst_dict in values.items():
            inst_medians = []
            for inst_id, times in inst_dict.items():
                if times:  # safeguard
                    inst_medians.append(median(times))
            if inst_medians:
                means_of_medians[param][v] = mean(inst_medians)

    # Plotting
    param_markers = {"p": "o", "c": "s", "d": "^", "l": "D"}
    plt.rcParams.update({
        "text.usetex": True,
        "font.family": "serif",
        "font.serif": ["Computer Modern"],
        "axes.unicode_minus": False
    })
    plt.figure(figsize=(8, 6))
    for param, values in means_of_medians.items():
        if not values:
            continue
        xs = sorted(values.keys())
        ys = [values[x] for x in xs]
        plt.plot(xs, ys, marker=param_markers[param], label=fr"${param}^*$")
        plt.tick_params(direction='in', labelsize=0.8*the_fontsize)

    plt.xlabel("Parameter Value", fontsize=1*the_fontsize)
    plt.ylabel("Mean of Medians Time", fontsize=1*the_fontsize)
    plt.grid(True, color='gray', linestyle='-', linewidth=0.5, alpha=0.3)
    plt.legend(fontsize=0.9*the_fontsize,
               handlelength=0.5,
               markerscale=2.0,
               loc="upper center",
               labelspacing=0.2,
               handletextpad=0.25,
               borderaxespad=0.2,
               borderpad=0.3,
               columnspacing=0.55,
               ncol=4)

    import matplotlib.ticker as mticker

    # After you plot everything, before saving/showing:

    ax = plt.gca()  # get current axis

    # Force scientific notation on y-axis with 10^-2
    formatter = mticker.ScalarFormatter(useMathText=True)
    formatter.set_powerlimits((-2, -2))  # force factor 10^-2
    ax.yaxis.set_major_formatter(formatter)

    # This ensures ticks like 0.02, 0.04... become 2, 4...
    ax.ticklabel_format(axis='y', style='sci', scilimits=(-2, -2), useMathText=True)

    # Hide the default offset text that Matplotlib places outside the axes
    ax.yaxis.offsetText.set_visible(False)

    # Put our own "×10⁻²" inside the plot, top-left corner (axes coordinates: (0,0)=bottom-left, (1,1)=top-right)
    ax.text(
        0.02, 0.97, r"$\times 10^{-2}$",
        transform=ax.transAxes,
        fontsize=0.8 * the_fontsize,
        va="top", ha="left",
        bbox=dict(facecolor="white", edgecolor="none", alpha=0.6)  # optional: small white background to improve contrast
    )

    if not save_path:
        save_path = f"plots/{folder.split('/',1)[1]}mean_of_medians_times.pdf"

    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches="tight")
    if show:
        plt.show()
    plt.close()

    return means_of_medians


"""
Plot mean solution times for (n,param) pairs:
    - One plot, shared x-axis
    - One y-axis per n, each with its own color
    - Unique line styles and markers for each parameter
"""
def plot_mean_times_by_n_pairs(folder, show=False, save_path=None, use_median=False):
    """
    Plot mean or median times vs parameter values, grouped by 'n'.

    Args:
        folder (str): Path to folder containing JSON files.
        show (bool): Whether to display the plot.
        save_path (str): File path to save the plot.
        use_median (bool): If True, use median instead of mean.
    """
    pattern = re.compile(r"^I_(\d+)_(\d+)_(\d+)_(\d+)(?:_(\d+))?-\d+_(ilp-bigM|ilp-indic)\.json$")
    grouped = {"p": {}, "c": {}, "d": {}, "l": {}}
    category = folder.split("/")[1]

    # --- Collect data ---
    for fname in os.listdir(folder):
        if not fname.endswith(".json"):
            continue
        match = pattern.match(fname)
        if not match:
            continue

        n, p, c, d, l, tag = match.groups()
        n = int(n)
        p, c, d = [int(x) / 100 for x in (p, c, d)]
        l = int(l) / 100 if l else None

        filepath = os.path.join(folder, fname)
        sesol = SESolution.from_json(filepath)
        time, _, _ = sesol.time_stats()

        for param, val in {"p": p, "c": c, "d": d, "l": l}.items():
            if val is None:
                continue
            grouped[param].setdefault(n, {}).setdefault(val, []).append(time)

    # --- Compute mean or median ---
    agg_func = median if use_median else mean
    aggregated = {
        param: {
            n_value: {v: agg_func(times) for v, times in param_values.items()}
            for n_value, param_values in n_groups.items()
        }
        for param, n_groups in grouped.items()
    }

    # --- Colors for n values ---
    color_cycle = plt.cm.get_cmap("tab10")
    n_values = sorted({n for param_data in aggregated.values() for n in param_data.keys()})
    n_colors = {n: color_cycle(i % 10) for i, n in enumerate(n_values)}

    # --- Styles and markers for parameters ---
    param_styles = {"p": "solid", "c": "dashed", "d": "dotted", "l": "dashdot"}
    param_markers = {"p": "o", "c": "s", "d": "^", "l": "D"}

    plt.rcParams.update({
        "text.usetex": True,
        "font.family": "serif",
        "font.serif": ["Computer Modern"],
        "axes.unicode_minus": False
    })

    # --- Create figure and axes ---
    fig, ax_base = plt.subplots(figsize=(10, 6))
    axes = [ax_base]
    for _ in range(1, len(n_values)):
        axes.append(ax_base.twinx())

    # Position additional y-axes
    if len(n_values) > 2:
        offset = 1.00
        for extra_ax in axes[1:]:
            extra_ax.spines["right"].set_position(("axes", offset))
            offset += 0.08

    params = ["p", "c", "d"] if category == "star" else ["p", "c", "d", "l"]

    # --- Plot for each n ---
    for axis, n in zip(axes, n_values):
        color = n_colors[n]
        axis.spines["right"].set_color(color)
        axis.tick_params(axis="y", colors=color)
        if n == 16:
            label_text = "Median Time (s)" if use_median else "Mean Time (s)"
            axis.set_ylabel(label_text, fontsize=24)


        for param in params:
            if n not in aggregated[param]:
                continue
            values = aggregated[param][n]
            xs = sorted(values.keys())
            ys = [values[x] for x in xs]
            axis.plot(
                xs,
                ys,
                linestyle=param_styles[param],
                marker=param_markers[param],
                color=color,
                label=fr"${param}^*$ ($n={n}$)",
            )
        axis.tick_params(direction='in', labelsize=20)

    # --- Labels and title ---
    if category == "star":
        ax_base.set_xlabel("Parameter Value", fontsize=24)
    else:
        ax_base.set_xlabel("Parameter Value", fontsize=24)
    agg_text = "Median" if use_median else "Mean"
    #

    ## --- Legend ---
        # --- Condensed Legend ---
    from matplotlib.lines import Line2D

    # 1) Legend for n (colors only)
    color_handles = [
        Line2D([0], [0], color=n_colors[n], lw=3) for n in n_values
    ]
    color_labels = [fr"$n={n}$" for n in n_values]

    # 2) Legend for parameters (style + marker only, in black)
    param_handles = [
        Line2D([0], [0],
               color="black",
               linestyle=param_styles[param],
               marker=param_markers[param],
               markersize=8,
               lw=2)
        for param in params
    ]
    param_labels = [fr"${param}^*$" for param in params]

    # Put both legends on the same figure
    first_legend = fig.legend(color_handles, color_labels,
                              loc="upper left", bbox_to_anchor=(0.22, 0.92),
                              fontsize=20, ncol=3, handlelength=1.125)
    fig.add_artist(first_legend)  # add manually so the second one doesn’t overwrite

    fig.legend(param_handles, param_labels,
               loc="lower left",
               bbox_to_anchor=(0.085, 0.125),
               fontsize=20, ncol=1)


    fig.tight_layout(rect=[0, 0, 1, 0.95])
    ax_base.grid(True, which='both', axis='both', color='lightgray')

    if category == "star":
        plt.xlim(0,2+0.025)
    else:
        plt.xlim(0,1+0.025)

    # --- Save or show ---
    if not save_path:
        stat_type = "median" if use_median else "mean"
        save_path = f"plots/{folder.split('/',1)[1]}{stat_type}_times_by_n_pairs.pdf"

    plt.savefig(save_path, dpi=300, bbox_inches="tight")
    if show:
        plt.show()
    plt.close()

    return aggregated




def plot_mean_of_medians_by_n_pairs(folder, show=False, save_path=None):
    """
    Plot mean-of-medians solution times vs parameter values, grouped by 'n'.

    Steps:
    - For each instance (ignoring run id -x), compute median across runs.
    - For each (n, param, value), compute mean across those instance medians.
    - Plot with shared x-axis, separate y-axes for each n.
    """
    pattern = re.compile(r"^I_(\d+)_(\d+)_(\d+)_(\d+)(?:_(\d+))?-(\d+)_(ilp-bigM|ilp-indic)\.json$")
    grouped = {"p": defaultdict(lambda: defaultdict(lambda: defaultdict(list))),
               "c": defaultdict(lambda: defaultdict(lambda: defaultdict(list))),
               "d": defaultdict(lambda: defaultdict(lambda: defaultdict(list))),
               "l": defaultdict(lambda: defaultdict(lambda: defaultdict(list)))}
    category = folder.split("/")[1]

    # --- Collect data ---
    for fname in os.listdir(folder):
        if not fname.endswith(".json"):
            continue
        match = pattern.match(fname)
        if not match:
            continue

        n, p, c, d, l, run_id, tag = match.groups()
        n = int(n)
        p, c, d = [int(x)/100 for x in (p, c, d)]
        l = int(l)/100 if l else None

        # instance identifier (ignoring run id)
        instance_id = f"I_{n}_{int(p*100)}_{int(c*100)}_{int(d*100)}"
        if l is not None:
            instance_id += f"_{int(l*100)}"

        filepath = os.path.join(folder, fname)
        sesol = SESolution.from_json(filepath)
        time, _, _ = sesol.time_stats()

        for param, val in {"p": p, "c": c, "d": d, "l": l}.items():
            if val is None:
                continue
            # param -> n -> param_value -> instance_id -> list of times
            grouped[param][n][val][instance_id].append(time)

    # --- Compute median across runs, then mean across instances ---
    aggregated = {}
    for param, n_groups in grouped.items():
        aggregated[param] = {}
        for n_value, param_values in n_groups.items():
            aggregated[param][n_value] = {}
            for v, inst_dict in param_values.items():
                inst_medians = []
                for inst_id, times in inst_dict.items():
                    if times:
                        inst_medians.append(median(times))
                if inst_medians:
                    aggregated[param][n_value][v] = mean(inst_medians)

    # --- Colors for n values ---
    color_cycle = plt.cm.get_cmap("tab10")
    n_values = sorted({n for param_data in aggregated.values() for n in param_data.keys()})
    n_colors = {n: color_cycle(i % 10) for i, n in enumerate(n_values)}

    # --- Styles and markers for parameters ---
    param_styles = {"p": "solid", "c": "dashed", "d": "dotted", "l": "dashdot"}
    param_markers = {"p": "o", "c": "s", "d": "^", "l": "D"}

    plt.rcParams.update({
        "text.usetex": True,
        "font.family": "serif",
        "font.serif": ["Computer Modern"],
        "axes.unicode_minus": False
    })

    # --- Create figure and axes ---
    fig, ax_base = plt.subplots(figsize=(10, 6))
    axes = [ax_base]
    for _ in range(1, len(n_values)):
        axes.append(ax_base.twinx())

    # Position additional y-axes
    if len(n_values) > 2:
        offset = 1.00
        for extra_ax in axes[1:]:
            extra_ax.spines["right"].set_position(("axes", offset))
            offset += 0.08

    params = ["p", "c", "d"] if category == "star" else ["p", "c", "d", "l"]

    # --- Plot for each n ---
    for axis, n in zip(axes, n_values):
        color = n_colors[n]
        axis.spines["right"].set_color(color)
        axis.tick_params(axis="y", colors=color)
        if n == 16:
            axis.set_ylabel("Mean of Medians Time (s)", fontsize=24)

        for param in params:
            if n not in aggregated[param]:
                continue
            values = aggregated[param][n]
            xs = sorted(values.keys())
            ys = [values[x] for x in xs]
            axis.plot(
                xs,
                ys,
                linestyle=param_styles[param],
                marker=param_markers[param],
                color=color,
                label=fr"${param}^*$ ($n={n}$)",
            )
        axis.tick_params(direction='in', labelsize=20)

    # --- Legends ---
    from matplotlib.lines import Line2D
    color_handles = [Line2D([0], [0], color=n_colors[n], lw=3) for n in n_values]
    color_labels = [fr"$n={n}$" for n in n_values]

    param_handles = [Line2D([0], [0],
                            color="black",
                            linestyle=param_styles[param],
                            marker=param_markers[param],
                            markersize=8, lw=2)
                     for param in params]
    param_labels = [fr"${param}^*$" for param in params]

    first_legend = fig.legend(color_handles, color_labels,
                              loc="upper left", bbox_to_anchor=(0.22, 0.92),
                              fontsize=20, ncol=3, handlelength=1.125)
    fig.add_artist(first_legend)
    fig.legend(param_handles, param_labels,
               loc="lower left",
               bbox_to_anchor=(0.085, 0.125),
               fontsize=20, ncol=1)

    fig.tight_layout(rect=[0, 0, 1, 0.95])
    ax_base.grid(True, which='both', axis='both', color='lightgray')

    if category == "star":
        plt.xlim(0, 2+0.025)
    else:
        plt.xlim(0, 1+0.025)

    # --- Save or show ---
    if not save_path:
        save_path = f"plots/{folder.split('/',1)[1]}mean_of_medians_times_by_n_pairs.pdf"

    plt.savefig(save_path, dpi=300, bbox_inches="tight")
    if show:
        plt.show()
    plt.close()

    return aggregated


#
##
###
####
#####


def analyze_instances(folder_path):
    """
    Loads all JSON instances from `folder_path` (like instances/A/.../C),
    computes the requested statistics across all instances in that folder, and
    saves plots to the mirrored path under plots/A/.../C as PDF at 300 dpi.
    """
    # ---- Mirror output folder under plots/ ----
    rel = os.path.relpath(folder_path, "instances")
    out_dir = os.path.join("plots", rel)
    os.makedirs(out_dir, exist_ok=True)

    # ---- Accumulators ----
    capacities = []
    paths_per_vertex = []
    traversal_times = []
    path_lengths = []
    conn_counts = Counter()

    # ---- Collect data ----
    for fname in os.listdir(folder_path):
        if not fname.endswith(".json"):
            continue
        inst = Instance.from_file(os.path.join(folder_path, fname))

        capacities.extend(inst.c.values())

        # Paths per vertex
        count_per_v = defaultdict(int)
        for P in inst.Pset:
            for v in inst.Vp[P]:
                count_per_v[v] += 1
        paths_per_vertex.extend(count_per_v.values())

        traversal_times.extend(inst.trt.values())

        for P in inst.Pset:
            path_lengths.append(len(inst.Rel.get(P, [])))

        # Connection types: single arc, antiparallel, undirected
        processed = set()
        for (u, v), val_uv in inst.Adj.items():
            pair = tuple(sorted((u, v)))
            if pair in processed or u == v:
                continue
            val_vu = inst.Adj.get((v, u))

            if val_uv == 1 and val_vu == 1:
                conn_counts["undirected"] += 1
            else:
                is_uv_dir = (val_uv == -1)
                is_vu_dir = (val_vu == -1)
                if is_uv_dir and is_vu_dir:
                    conn_counts["antiparallel"] += 1
                elif is_uv_dir ^ is_vu_dir:
                    conn_counts["single_arc"] += 1

            processed.add(pair)

    # ---- Describe helper ----
    def describe(data):
        if not data:
            return {'min': None, 'max': None, 'mean': None, 'std': None}
        arr = np.asarray(data)
        return {
            'min': float(np.min(arr)),
            'max': float(np.max(arr)),
            'mean': float(np.mean(arr)),
            'std': float(np.std(arr, ddof=0))
        }

    stats = {
        'capacities': describe(capacities),
        'paths_per_vertex': describe(paths_per_vertex),
        'traversal_times': describe(traversal_times),
        'path_lengths': describe(path_lengths),
        'connection_types': dict(conn_counts),
    }

    # ================== PLOTS ==================

    # ---- 1) Compact 2x2 histograms with integer ticks of step 1 ----
    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    fig.suptitle("Instance Statistics Overview", fontsize=14, weight='bold')
    datasets = [
        (capacities,       "Capacities",         "Capacity"),
        (paths_per_vertex, "Paths per Vertex",   "\\# Paths"),
        (traversal_times,  "Traversal Times",    "Time"),
        (path_lengths,     "Path Lengths",       "Length (\\#edges)"),
    ]
    for ax, (data, title, xlabel) in zip(axes.flatten(), datasets):
        if data:
            min_val = int(np.floor(min(data)))
            max_val = int(np.ceil(max(data)))
            bins = np.arange(min_val, max_val + 2)  # +2 so last bin includes max_val
            ax.hist(data, bins=bins, edgecolor="black", align='left')
            ax.axvline(np.mean(data), linestyle="--", linewidth=1, label=f"mean={np.mean(data):.2f}")
            ax.legend(fontsize=8)
            ax.set_xticks(range(min_val, max_val + 1))
        else:
            ax.text(0.5, 0.5, "No data", ha="center", va="center")

        ax.set_title(title, fontsize=11)
        ax.set_xlabel(xlabel, fontsize=10)
        ax.set_ylabel("Frequency", fontsize=10)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(os.path.join(out_dir, "histograms_compact.pdf"), dpi=300)
    plt.close(fig)

    # ---- 2) Boxplot ----
    fig, ax = plt.subplots(figsize=(8, 6))
    data_box = [capacities, paths_per_vertex, traversal_times, path_lengths]
    labels = ["Capacities", "Paths/Vertex", "Traversal Times", "Path Lengths"]
    ax.boxplot(data_box, patch_artist=True, showmeans=True)
    ax.set_xticklabels(labels, rotation=15)
    ax.set_ylabel("Values")
    ax.set_title("Instance Statistics – Boxplot")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "summary_boxplot.pdf"), dpi=300)
    plt.close(fig)

    # ---- 3) Violin plot ----
    fig, ax = plt.subplots(figsize=(8, 6))
    parts = ax.violinplot(
        data_box,
        showmeans=True,
        showextrema=True,
        showmedians=True
    )
    ax.set_xticks(np.arange(1, len(labels)+1))
    ax.set_xticklabels(labels, rotation=15)
    ax.set_ylabel("Values")
    ax.set_title("Instance Statistics – Violin")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "summary_violin.pdf"), dpi=300)
    plt.close(fig)

    # ---- 4) Connection type pie chart ("cake") ----
    fig, ax = plt.subplots(figsize=(6, 6))
    total_edges = sum(conn_counts.values())
    if total_edges:
        labels_pie = ["single_arc", "antiparallel", "undirected"]
        sizes = [conn_counts.get(k, 0) for k in labels_pie]
        ax.pie(sizes, labels=labels_pie, autopct="%1.1f%%", startangle=90)
        ax.set_title("Connection Types Distribution")
    else:
        ax.text(0.5, 0.5, "No edges", ha="center", va="center")
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "connection_types_cake.pdf"), dpi=300)
    plt.close(fig)

    # ---- Optional: numeric summary ----
    summary_out_dir = f"summaries/{out_dir.split('/',1)[1]}"
    with open(os.path.join(summary_out_dir, "summary_stats.txt"), "w") as f:
        for k, v in stats.items():
            f.write(f"{k}: {v}\n")

    print(f"Saved plots to: {out_dir}")
    return stats

#
##
###
####
#####

def analyze_instances_by_category(folder_path):
    """
    Group instances by prefix: I_X_*
    grouped histograms, boxplots, and violin plots, colored by category.
    """
    # ---- Apply global LaTeX font style ----
    plt.rcParams.update({
        "text.usetex": True,
        "font.family": "serif",
        "font.serif": ["Computer Modern"],
        "axes.unicode_minus": False
    })

    the_fontsize = 22

    # ---- Detect categories automatically ----
    categories = sorted({
        re.match(r"(I_\d{2}_)", fname).group(1)
        for fname in os.listdir(folder_path)
        if fname.endswith(".json") and re.match(r"I_\d{2}_", fname)
    })

    category_data = {cat: {"capacities": [], "paths_per_vertex": [],
                           "traversal_times": [], "path_lengths": []}
                     for cat in categories}

    # Mirror output folder
    rel = os.path.relpath(folder_path, "instances")
    out_dir = os.path.join("plots", rel)
    os.makedirs(out_dir, exist_ok=True)

    # ---- Collect data by category ----
    for fname in os.listdir(folder_path):
        if not fname.endswith(".json"):
            continue
        inst = Instance.from_file(os.path.join(folder_path, fname))
        cat = next((c for c in categories if fname.startswith(c)), None)
        if cat is None:
            continue

        category_data[cat]["capacities"].extend(inst.c.values())
        # Paths per vertex
        count_per_v = defaultdict(int)
        for P in inst.Pset:
            for v in inst.Vp[P]:
                count_per_v[v] += 1
        category_data[cat]["paths_per_vertex"].extend(count_per_v.values())
        category_data[cat]["traversal_times"].extend(inst.trt.values())
        for P in inst.Pset:
            category_data[cat]["path_lengths"].append(len(inst.Rel.get(P, [])))

    data_keys = ["capacities", "paths_per_vertex", "traversal_times", "path_lengths"]
    labels = ["Capacities", "Paths/Vertex", "Traversal Times", "Path Lengths"]
    colors = ["C0", "C1", "C2", "C3", "C4"]

    # ---- 1) Grouped Histograms with mean lines ----
    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    fig.suptitle("Grouped Instance Statistics by Category", fontsize=14, weight='bold')
    for ax, key, label in zip(axes.flatten(), data_keys, labels):
        all_data = []
        for cat in categories:
            all_data.extend(category_data[cat][key])
        if not all_data:
            ax.text(0.5, 0.5, "No data", ha="center", va="center")
            continue

        min_val = int(np.floor(min(all_data)))
        max_val = int(np.ceil(max(all_data)))
        bins = np.arange(min_val, max_val + 2)  # +2 for last bin
        width = 0.7 / len(categories)  # slightly closer bars

        for i, cat in enumerate(categories):
            data = category_data[cat][key]
            if not data:
                continue
            counts, _ = np.histogram(data, bins=bins)
            positions = np.arange(min_val, max_val + 1) + (i - (len(categories)-1)/2) * width
            ax.bar(positions, counts, width=width, color=colors[i % len(colors)], label=cat[2:4])

            # Add mean line
            if data:
                mean_val = np.mean(data)
                ax.axvline(mean_val, color=colors[i % len(colors)], linestyle='--', linewidth=1)
                ymax = max(counts) if len(counts) > 0 else 0
                ax.text(mean_val, ymax + 0.5, f"{mean_val:.1f}",
                        color=colors[i % len(colors)], ha="center", va="bottom", fontsize=8)

        ax.set_xticks(np.arange(min_val, max_val + 1))
        ax.set_xlabel(label)
        ax.set_ylabel("Frequency")
        ax.set_title(label)
        ax.legend(title="$n$")

        # Axis style tweaks
        ax.tick_params(axis="x", bottom=False, labelbottom=True)
        ax.tick_params(axis="y", direction="in")

    plt.tight_layout(rect=[0,0,1,0.95])
    plt.savefig(os.path.join(out_dir, "grouped_histograms.pdf"), dpi=300)
    plt.close(fig)

    # ---- 2) Boxplot ----
    fig, ax = plt.subplots(figsize=(10, 6))
    data_box = []
    box_positions = []
    box_labels = []
    box_colors = []
    pos = 1
    for key, label in zip(data_keys, labels):
        for i, cat in enumerate(categories):
            data_box.append(category_data[cat][key])
            box_positions.append(pos)
            box_labels.append(f"{label}-{cat[2:4]}")
            box_colors.append(colors[i % len(colors)])
            pos += 0.66
        pos += 0.5  # reduced gap between groups

    bplot = ax.boxplot(data_box, positions=box_positions, patch_artist=True, showmeans=True)
    for patch, color in zip(bplot['boxes'], box_colors):
        patch.set_facecolor(color)

    # X ticks grouped by label
    ax.set_xticks([(min(g)+max(g))/2 for g in np.array_split(box_positions, len(data_keys))])
    ax.set_xticklabels(labels)
    ax.set_ylabel("Values")
    ax.set_title("Grouped Boxplots by Category")
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))

    # Legend
    handles = [plt.Rectangle((0,0),1,1,facecolor=colors[i % len(colors)]) for i in range(len(categories))]
    ax.legend(handles, [cat[2:4] for cat in categories], title="$n$", fontsize = the_fontsize)

    # Axis style tweaks
    ax.tick_params(axis="x", bottom=False, labelbottom=True)
    ax.tick_params(axis="y", direction="in")

    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "grouped_boxplot.pdf"), dpi=300)
    plt.close(fig)

    # ---- 3) Violin plot ----
    fig, ax = plt.subplots(figsize=(10, 6))
    parts = ax.violinplot(data_box, positions=box_positions, showmeans=True, showmedians=True, showextrema=True)
    for patch, color in zip(parts['bodies'], box_colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)

    ax.set_xticks([(min(g)+max(g))/2 for g in np.array_split(box_positions, len(data_keys))])
    ax.set_xticklabels(labels, fontsize = the_fontsize)
    ax.set_ylabel("Values", fontsize = the_fontsize)
    #
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))

    # Legend
    handles = [plt.Rectangle((0,0),1,1,facecolor=colors[i % len(colors)], alpha=0.6) for i in range(len(categories))]
    ax.legend(handles, [cat[2:4] for cat in categories], title="$n$", title_fontsize=the_fontsize, fontsize = the_fontsize)

    # Axis style tweaks
    ax.tick_params(axis="x", bottom=False, labelbottom=True)
    ax.tick_params(axis="y", direction="in", labelsize=the_fontsize)

    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "grouped_violin.pdf"), dpi=300)
    plt.close(fig)

    print(f"Saved grouped plots to: {out_dir}")
    return category_data



def generate_scatterplots(log_scale=False):

    plt.rcParams.update({
        "text.usetex": True,
        "font.family": "serif",
        "font.serif": ["Computer Modern"],
        "axes.unicode_minus": False
    })

    the_fontsize = 36

    # Define the categories and their paths
    categories = {
        "star": "results/star/all/raw",
        "path": "results/path/all/raw",
        "osm": "results/osm/river-based/raw"
    }

    colors = {
        "star": "tab:blue",
        "path": "tab:orange",
        "osm": "tab:green"
    }

    # Collect results
    results = {"time": {"star": [], "path": [], "osm": []},
               "dl": {"star": [], "path": [], "osm": []}}

    ratio = {"time": {"star": [], "path": [], "osm": []},
               "dl": {"star": [], "path": [], "osm": []}}

    # Also store the solver type for marker shape
    markers = {"time": {"star": [], "path": [], "osm": []},
               "dl": {"star": [], "path": [], "osm": []}}

    for cat, folder in categories.items():
        if not os.path.exists(folder):
            continue
        files = [f for f in os.listdir(folder) if f.endswith(".json")]

        # Group files by instance id without solver
        instances = {}
        for f in files:
            with open(os.path.join(folder, f)) as fh:
                data = json.load(fh)
            base_id = data["instance_id"]
            solver = data["solver"]
            avg_time = np.mean(data["time"])
            dl_val = data["values"]["dl"]

            if base_id not in instances:
                instances[base_id] = {}
            instances[base_id][solver] = {"time": avg_time, "dl": dl_val}

        # Pair relax with the exact solver and store marker
        for iid, solvers in instances.items():
            if "ilp-relax" in solvers:
                exact_solver = [s for s in solvers if s != "ilp-relax"]
                if len(exact_solver) == 1:
                    exact_solver = exact_solver[0]
                    results["time"][cat].append((solvers["ilp-relax"]["time"], solvers[exact_solver]["time"]))
                    results["dl"][cat].append((solvers["ilp-relax"]["dl"], solvers[exact_solver]["dl"]))
                    ratio["time"][cat].append((solvers["ilp-relax"]["time"]/solvers[exact_solver]["time"]))
                    if solvers[exact_solver]["dl"] > 0:
                        ratio["dl"][cat].append((solvers["ilp-relax"]["dl"]/solvers[exact_solver]["dl"]))
                    marker = 'o' if 'indic' in exact_solver else 's'
                    markers["time"][cat].append(marker)
                    markers["dl"][cat].append(marker)

    # Mapping for LaTeX-friendly goal names
    goal_names = {"time": "time", "dl": "$d^*$"}

    # Table header
    header = r"""\begin{tabular}{rrrrrrr}\toprule
    & \multicolumn{3}{c}{\cellcolor{gray!10}time} & \multicolumn{3}{c}{\cellcolor{gray!20}$d^*$} \\
    & mean & std & median & mean & std & median \\
    \hline
    """

    rows = ""
    for cat in ["star", "path", "osm"]:
        row = [cat]
        for goal in ["time", "dl"]:
            data = ratio[goal][cat]
            row.extend([f"{{\\footnotesize [{np.min(data):.3f}, {np.max(data):.3f}]}} {np.mean(data):.3f}", f"{np.std(data):.3f}", f"{np.median(data):.3f}"])
        rows += " & ".join(row) + r" \\" + "\n"

    footer = r"\bottomrule\end{tabular}"

    # Combine table
    table_content = header + rows + footer

    # Write to file
    with open("summaries/relaxed-stats.tex", "w") as f:
        f.write(table_content)
    print("Saved latex table")

    os.makedirs("plots", exist_ok=True)

    # Mapping of category to file path
    save_paths = {
        "star": {"time" : "plots/star/all/raw/relaxed-ratios-ordered-time.pdf", "dl" : "plots/star/all/raw/relaxed-ratios-ordered-dl.pdf"},
        "path": {"time" : "plots/path/all/raw/relaxed-ratios-ordered-time.pdf", "dl" : "plots/path/all/raw/relaxed-ratios-ordered-dl.pdf"},
        "osm": {"time" : "plots/osm/river-based/raw/relaxed-ratios-ordered-time.pdf", "dl" : "plots/osm/river-based/raw/relaxed-ratios-ordered-dl.pdf"}
    }


    for cat in ["star", "path", "osm"]:
        for goal in ["time", "dl"]:
            data = np.array(ratio[goal][cat])
            data_sorted = -np.sort(-data)  # Sort decreasingly

            plt.figure(figsize=(6, 4))
            plt.plot(data_sorted, marker='o', linestyle='-', markersize=2, label=goal)
            plt.axhline(y=1, color='gray', linestyle='--', linewidth=1)
            plt.xlabel("Index (sorted)", fontsize = the_fontsize)
            plt.ylabel(f"Ratio ({goal})", fontsize = the_fontsize)
            #
            plt.tick_params(axis='both', which='major', labelsize=0.8*the_fontsize, direction='in')
            plt.grid(True)
            plt.tight_layout()


            # Ensure directory exists
            os.makedirs(os.path.dirname(save_paths[cat][goal]), exist_ok=True)

            # Save plot
            plt.savefig(save_paths[cat][goal])
            print(f"Saved plot (relaxed-ratios-ordered) for {cat}, {goal}.")
            plt.close()

    def plot_scatter_with_insets(metric, filename):
        fig, ax_main = plt.subplots(figsize=(8,6))

        all_x = []
        all_y = []

        for cat in categories.keys():
            data = np.array(results[metric][cat])
            if len(data) == 0:
                continue
            x_raw, y_raw = data[:,0], data[:,1]
            marker_list = markers[metric][cat]
            if log_scale:
                x_raw, y_raw = np.log10(x_raw+1), np.log10(y_raw+1)

            all_x.append(x_raw)
            all_y.append(y_raw)

            # Plot points grouped by marker to allow legend
            for m in ['o', 's']:
                x_m = [xi for xi, mk in zip(x_raw, marker_list) if mk == m]
                y_m = [yi for yi, mk in zip(y_raw, marker_list) if mk == m]
                if len(x_m) > 0:
                    ax_main.scatter(x_m, y_m, color=colors[cat], marker=m, alpha=0.7, label=cat if m=='o' else None, s=20)

            # Regression line
            coeffs = np.polyfit(x_raw, y_raw, 1)
            x_line = np.linspace(min(x_raw), max(x_raw), 100)
            y_line = coeffs[0]*x_line + coeffs[1]
            ax_main.plot(x_line, y_line, color=colors[cat], linestyle="--")

        # Diagonal and difference lines
        all_x = np.concatenate(all_x)
        all_y = np.concatenate(all_y)
        min_val = min(all_x.min(), all_y.min())
        max_val = max(all_x.max(), all_y.max())
        ax_main.plot([min_val, max_val], [min_val, max_val], "k-", linewidth=1)
        differences = [0.1, 0.2, 0.4]
        for d in differences:
            ax_main.plot([min_val, max_val], [(1+d)*min_val, (1+d)*max_val], 'k:', linewidth=1)
            ax_main.plot([min_val, max_val], [min_val/(1+d), max_val/(1+d)], 'k:', linewidth=1)

        if log_scale:
            text_metric = "$1\,+$\,Time" if metric == "time" else "$1+d^*$"
        else:
            text_metric = "Time" if metric == "time" else "$d^*$"
        ax_main.set_xlabel(f"relaxed ILP [{text_metric}]", fontsize = the_fontsize)
        ax_main.set_ylabel(f"ILP [{text_metric}]", fontsize = the_fontsize)
        #
        ax_main.legend(
            fontsize=0.95*the_fontsize,
            handlelength=0.5,
            markerscale=2.0,
            loc="lower center",
            bbox_to_anchor=(0.6125, 0.0),
            labelspacing=0.2,     # default is 0.5
            handletextpad=0.3,    # default is 0.8
            borderaxespad=0.2,    # default is 0.5
            borderpad=0.3          # default is 0.4
        )
        ax_main.set_xlim(min_val-0.1, max_val+0.1)
        ax_main.set_ylim(min_val-0.1, max_val+0.1)
        ax_main.tick_params(axis='both', which='major', labelsize=0.8*the_fontsize, direction='in')
        ax_main.grid(
            True,
            color='gray',       # light gray
            linestyle='-',
            linewidth=0.5,
            alpha=0.3
        )


        inset_width = 0.27
        inset_height = 0.27

        for i, cat in enumerate(categories.keys()):
            data = np.array(results[metric][cat])
            if len(data) == 0:
                continue
            x_raw, y_raw = data[:,0], data[:,1]
            marker_list = markers[metric][cat]
            if log_scale:
                x_raw, y_raw = np.log10(x_raw+1), np.log10(y_raw+1)

            inset_bottom = i * inset_height
            ax_inset = inset_axes(ax_main, width=f"{inset_width*100}%", height=f"{inset_height*100}%",
                                  loc='lower right', bbox_to_anchor=(0, inset_bottom-0.01, 1.01, 1.01), bbox_transform=ax_main.transAxes)

            for m in ['o', 's']:
                x_m = [xi for xi, mk in zip(x_raw, marker_list) if mk == m]
                y_m = [yi for yi, mk in zip(y_raw, marker_list) if mk == m]
                if len(x_m) > 0:
                    ax_inset.scatter(x_m, y_m, color=colors[cat], marker=m, alpha=0.7, s=20)

            coeffs = np.polyfit(x_raw, y_raw, 1)
            x_line = np.linspace(min(x_raw), max(x_raw), 100)
            y_line = coeffs[0]*x_line + coeffs[1]
            ax_inset.plot(x_line, y_line, color=colors[cat], linestyle='--')

            min_c, max_c = min(x_raw.min(), y_raw.min()), max(x_raw.max(), y_raw.max())
            margin = 0.05 * (max_c - min_c)
            ax_inset.plot([min_c, max_c], [min_c, max_c], 'k-', linewidth=1)
            for d in differences:
                ax_inset.plot([min_c, max_c], [(1+d)*(min_c), (1+d)*(max_c)], 'k:', linewidth=1)
                ax_inset.plot([min_c, max_c], [min_c/(1+d), max_c/(1+d)], 'k:', linewidth=1)

            ax_inset.set_xlim(min_c - margin, max_c + margin)
            ax_inset.set_ylim(min_c - margin, max_c + margin)
            ax_inset.set_title("")
            ax_inset.tick_params(direction='in')
            ax_inset.set_xticks([])
            ax_inset.set_yticks([])


        plt.tight_layout()
        plt.savefig(filename)
        plt.close()

    addendum = "-log" if log_scale else ""
    plot_scatter_with_insets("time", f"plots/scatter_relax_time{addendum}.pdf")
    plot_scatter_with_insets("dl", f"plots/scatter_relax_dl{addendum}.pdf")


def main():
    for results_dir in ["results/star/all/raw/","results/path/all/raw/"]:
        plot_mean_times(results_dir)
        plot_mean_times(results_dir, use_median = True)
        plot_mean_of_medians(results_dir)
        plot_mean_times_by_n_pairs(results_dir)
        plot_mean_times_by_n_pairs(results_dir, use_median = True)
        plot_mean_of_medians_by_n_pairs(results_dir)
        instances_dir = results_dir.replace("results", "instances")
        stats = analyze_instances(instances_dir)
        stats = analyze_instances_by_category(instances_dir)
    generate_scatterplots(log_scale=True)
    generate_scatterplots(log_scale=False)

# --------------------------------------

if __name__ == "__main__":
    main()
