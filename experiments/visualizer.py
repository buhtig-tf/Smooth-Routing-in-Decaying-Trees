import os
import pickle
#
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyArrowPatch
from matplotlib.lines import Line2D
from matplotlib.path import Path
import matplotlib.colors as mcolors
import matplotlib.cm as cm
from matplotlib.colors import LinearSegmentedColormap
import osmnx as ox
#
from instance import Instance
from ilp import ILPSolver
from osm_instance_creator import assign_zone, get_small_german_river_city


def visualize_solution(instance, ilp_solution, goal=None, filename=None):
    def assign_colors(paths):
        prop_cycle = plt.rcParams['axes.prop_cycle']
        colors = prop_cycle.by_key()['color']
        return {p: colors[i % len(colors)] for i, p in enumerate(paths)}

    def make_arc_path(x1, x2, height):
        verts = [(x1, 0), ((x1 + x2) / 2, height), (x2, 0)]
        codes = [Path.MOVETO, Path.CURVE3, Path.CURVE3]
        return Path(verts, codes)

    def texify_vertex(v):
        if v.startswith("v") and v[1:].isdigit():
            return rf"$v_{{{v[1:]}}}$"
        return rf"${v}$"

    def texify_path(p):
        if p.startswith("P") and p[1:].isdigit():
            return rf"$P_{{{p[1:]}}}$"
        return rf"${p}$"

    plt.rcParams.update({
        "text.usetex": True,
        "font.family": "serif",
        "font.serif": ["Computer Modern Roman"],
    })

    V = instance.V
    c = instance.c
    Adj = instance.Adj
    d = instance.d
    trt = instance.trt
    Pset = instance.Pset
    Rel = instance.Rel
    x = ilp_solution

    V_pos = {v: i for i, v in enumerate(V)}
    colors = assign_colors(Pset)

    width = 8
    nomin = 2.718
    height = width / nomin
    fig, ax = plt.subplots(figsize=(width, height))

    ax.spines['bottom'].set_visible(False)
    ax.xaxis.set_ticks_position('none')
    ax.set_xticks([])

    max_time = max(d.values())
    ax.set_ylim(-0.7, max_time + 1)
    ax.set_xlim(-0.1, len(V) - (1-0.1))


    # Draw edges/arcs
    the_eps = 0.06
    for u in V:
        for v in V:
            if u == v:
                continue
            if (u, v) in Adj:
                x1, x2 = V_pos[u], V_pos[v]
                x1x, x2x = sorted([x1 + 0.02, x2 - 0.02])
                if Adj[(u, v)] == 1:
                    # Undirected edge
                    ax.plot([x1x, x2x], [0, 0], color='black', linewidth=3, zorder=3)
                elif Adj[(u, v)] == -1:
                    if (v,u) in Adj:
                        arc_height = 0.75 if x1 < x2 else -0.75
                    else: arc_height = 0
                    if x1 < x2:
                        arc_path = make_arc_path(x1x+the_eps, x2x-the_eps, arc_height)
                    else:
                        arc_path = make_arc_path(x2x-1.5*the_eps, x1x+1.5*the_eps, arc_height)
                    arrow = FancyArrowPatch(path=arc_path, arrowstyle='-|>',
                                            mutation_scale=15, color='black',
                                            linewidth=2, zorder=3)
                    ax.add_patch(arrow)



    # Node style
    node_radius = 0.1 # in axes fraction, small enough
    for v in V:
        x_ = V_pos[v]
        y_ = 0  # baseline

        # convert data coordinates to axes coordinates
        ax_x = (x_ - ax.get_xlim()[0]) / (ax.get_xlim()[1] - ax.get_xlim()[0])
        ax_y = (y_ - ax.get_ylim()[0]) / (ax.get_ylim()[1] - ax.get_ylim()[0])

        ellipse = patches.Ellipse(
            (x_, y_),       # center coordinates
            width=1.1/(nomin ** 2),        # total width (along x-axis)
            height=1.1,       # total height (along y-axis)
            angle=0,       # rotation angle in degrees (counter-clockwise)
            facecolor='lightblue',
            edgecolor='black',
            lw=1.2,
            zorder=5
        )
        ax.add_patch(ellipse)

        # capacity inside
        ax.text(ax_x, ax_y, str(c[v]),
                ha='center', va='center',
                fontsize=10, transform=ax.transAxes, zorder=6)

        # vertex label below
        ax.text(ax_x, ax_y - 0.03, rf"$v_{{{v[1:]}}}$",
                ha='center', va='top',
                fontsize=16, transform=ax.transAxes)



    # Deadlines
    for (u, v), val in d.items():
        if u not in V_pos or v not in V_pos:
            continue
        x1, x2 = V_pos[u], V_pos[v]
        if Adj.get((u, v), 0) == 1:
            ax.hlines(y=val, xmin=x1, xmax=x2, colors='red', linestyles='dashed', linewidth=3, alpha=0.6)
        elif Adj.get((u, v), 0) == -1:
            ax.annotate('', xy=(x2, val), xytext=(x1, val),
                        arrowprops=dict(arrowstyle='->', color='red', linestyle='dashed',
                                        linewidth=3, alpha=0.6), zorder=4)

    # Path lines
    for P in Pset:
        color = colors.get(P, 'gray')
        for (v, w) in Rel[P]:
            t_depart = x[P, v, w]
            t_arrive = t_depart + trt[(v, w)]
            x_v = V_pos[v]
            x_w = V_pos[w]

            # Vertical connection from predecessor
            preds = [e for e in Rel[P] if e[1] == v]
            for (u, _) in preds:
                t_arrive_pred = x[P, u, v] + trt[(u, v)]
                ax.plot([x_v, x_v], [t_depart, t_arrive_pred], color=color, linewidth=2, zorder=2)

            ax.plot([x_v, x_w], [t_depart, t_arrive], color=color, linewidth=3, zorder=5)

    ax.set_ylabel("Time", fontsize=14)
    if goal is not None:
        if goal in ["lat", "gap", "cap"]:
            goal_text = rf"$\mathtt{{{goal}}}$"
        else:
            goal_text = rf"$\mathtt{{lgc}}$"
        ax.set_title(f"Path-Time Schedule (optimizing {goal_text})", fontsize=24)

    ax.set_yticks(range(0, int(max_time) + 2))
    ax.tick_params(axis='y', direction='in', length=5)
    ax.grid(True, which='both', axis='both', color='lightgray', alpha=0.5)

    # Legend
    legend_elements = [
        Line2D([0], [0], color=colors[p], lw=4, label=texify_path(p))
        for p in Pset
    ]
    ax.legend(handles=legend_elements,
              loc='upper left', ncol=2,
        title_fontsize=12, fontsize=12,
        handlelength=1.0,    # shorten line
        handletextpad=0.3,   # tighter label spacing
        columnspacing=1.1    # reduce gap between columns
    )

    plt.tight_layout()
    if filename:
        plt.savefig(filename, format='pdf', bbox_inches='tight')
        print(f"Figure saved to {filename}")
    else:
        plt.show()


#
##
###
####
#####
def visualize_osm(
    index: int = None,
    instance_id: str = None,
    filepath: str = "instances/osm/river-based/raw/",
    show_flood_lines=False,
    save_to_pdf=True,
    mode="river-based",
    dpi=300
):


    # -------------------------------
    # Load instance
    # -------------------------------
    focus_group = ["all","edges","nodes"]
    if index is not None:
        idx = index
        show_paths = False
    elif instance_id is not None:
        idx = int(instance_id.split("_")[1])
        Ix = Instance.from_file(f"{filepath}{instance_id}")
        Pset, Rel = Ix.Pset, Ix.Rel
        show_paths = True
        focus_group = ["plain"]
    else:
        print("Idx or instance id must be given")
        return

    city_data = get_small_german_river_city(idx)
    city, river_names = city_data["city"], city_data["river"]

    file_path = os.path.join("osm-models", mode, f"{city.replace(' ', '_')}.pkl")
    if not os.path.exists(file_path):
        print(f"No saved model found at {file_path}. Run construct_osm_model.")
        return
    with open(file_path, "rb") as f:
        model = pickle.load(f)
    print(f"Model loaded from {file_path}")

    G, G_proj = model["G"], model["G_proj"]
    Adj, d = model["Adj"], model["d"]
    edge_to_river_pt = model["edge_to_river_pt"]
    river_geoms, river_lines = model["river_geoms"], model["river_lines"]
    node_dist_to_river = model["node_dist_to_river"]



    for focus in focus_group:
        # -------------------------------
        # Colormap and normalization
        # -------------------------------
        min_deadline, max_deadline = min(d.values()), max(d.values())
        if focus == "edges":
            cmap = LinearSegmentedColormap.from_list("custom_cmap", ["red", "#FF8000", "yellow", "green"], N=256)
        if focus == "all":
            cmap = LinearSegmentedColormap.from_list("custom_cmap", ["#DDDDDD", "#999999", "#000000"], N=256)
        norm = mcolors.Normalize(vmin=min_deadline, vmax=max_deadline)

        # -------------------------------
        # Edge colors and widths
        # -------------------------------
        if focus in ["nodes","plain"]:
            edge_colors = ["#999999" for u, v, _, _ in G_proj.edges(keys=True, data=True)]
        else:
            edge_colors = [cmap(norm(d.get((u, v), min_deadline))) for u, v, _, _ in G_proj.edges(keys=True, data=True)]
        edge_widths = [1 if Adj.get((u, v)) == 1 else 2.5 for u, v, _, _ in G_proj.edges(keys=True, data=True)]

        # -------------------------------
        # Plot base graph
        # -------------------------------
        plt.rcParams.update({
            "text.usetex": True,           # Enable LaTeX rendering
            "font.family": "serif",        # Use serif font family
            "font.size": 14,               # Base font size
            "axes.titlesize": 20,          # Title font size
            "axes.labelsize": 16,          # Axis labels
            "xtick.labelsize": 14,         # Tick labels
            "ytick.labelsize": 14,
            "legend.fontsize": 14,
            "figure.titlesize": 22
        })

        fig, ax = ox.plot_graph(
            G_proj,
            edge_color=edge_colors,
            edge_linewidth=edge_widths,
            node_size=1,
            bgcolor="white",
            figsize=(10, 10),
            show=False,
            close=False,
        )

        #
        # ZONES
        #

        node_dist_to_river_filtered = {n: d for n, d in node_dist_to_river.items() if n in G_proj.nodes}
        node_zones = {node: assign_zone(dist) for node, dist in node_dist_to_river_filtered.items()}

        zone_colors = {
            "0": "red",
            "A": "#FF8000", # orange
            "B": "yellow",
            "C": "green",
        }

        import matplotlib.patches as mpatches

        if focus not in ["edges", "plain"]:
            legend_patches = [
                mpatches.Patch(color=color, label=f"{zone}")
                for zone, color in zone_colors.items()
            ]

            custom_loc = {0: "lower right", 1: "lower right", 2: "upper right", 3: "upper left", 4: "upper left", 5: "lower right", 6: "upper right", 7: "upper left", 8: "right", 9: "lower left"}

            ax.legend(handles=legend_patches, loc=custom_loc[idx], title="Zone", title_fontsize=32, fontsize=32)

            #
            # DRAW NODES
            #
            for node, data in G_proj.nodes(data=True):
                zone = node_zones[node]
                ax.scatter(
                    data["x"], data["y"],
                    color=zone_colors[zone],
                    s=3,       # node size
                    zorder=5,   # ensures it's above edges
                    alpha=0.7
                )

        # -------------------------------
        # Plot river lines
        # -------------------------------
        if not river_lines.empty:
            if river_names and "name" in river_lines.columns:
                pattern = "|".join([rf"{name}" for name in river_names])
                river_filtered = river_lines[river_lines["name"].str.contains(pattern, case=False, na=False)]
            else:
                river_filtered = river_lines
            if not river_filtered.empty:
                river_proj = river_filtered.to_crs(G_proj.graph["crs"])
                river_proj.plot(ax=ax, color="deepskyblue", linewidth=3)

        # -------------------------------
        # Plot paths (if instance mode)
        # -------------------------------
        if show_paths:
            import numpy as np
            path_cmap = plt.colormaps.get_cmap("tab10")
            x_vals = [data["x"] for _, data in G_proj.nodes(data=True)]
            y_vals = [data["y"] for _, data in G_proj.nodes(data=True)]
            x_range, y_range = max(x_vals) - min(x_vals), max(y_vals) - min(y_vals)

            for i, pname in enumerate(Pset):
                path_edges = Rel[pname]
                color = path_cmap(i % 10)
                for (u, v) in path_edges[:-1]:
                    x0, y0 = G_proj.nodes[u]["x"], G_proj.nodes[u]["y"]
                    x1, y1 = G_proj.nodes[v]["x"], G_proj.nodes[v]["y"]
                    ax.plot([x0, x1], [y0, y1], color=color, alpha=0.33, linewidth=4, linestyle="-")

                # Add arrow to last segment
                last_u, last_v = path_edges[-1]
                dx, dy = G_proj.nodes[last_v]["x"] - G_proj.nodes[last_u]["x"], G_proj.nodes[last_v]["y"] - G_proj.nodes[last_u]["y"]
                ax.arrow(
                    G_proj.nodes[last_u]["x"], G_proj.nodes[last_u]["y"], dx, dy,
                    color=color, alpha=0.33, linewidth=4,
                    head_width=0.01 * x_range, head_length=0.005 * y_range,
                    length_includes_head=True,
                )

        # -------------------------------
        # Plot flood lines
        # -------------------------------
        if show_flood_lines and river_geoms is not None:
            for (u, v), river_info in edge_to_river_pt.items():
                if river_info is None:
                    continue
                river_pt, closest_endpoint, distance_m = river_info
                x_node, y_node = (
                    (G_proj.nodes[u]["x"], G_proj.nodes[u]["y"])
                    if closest_endpoint == "u"
                    else (G_proj.nodes[v]["x"], G_proj.nodes[v]["y"])
                )
                ax.plot([river_pt.x, x_node], [river_pt.y, y_node], color="red", alpha=0.2, linestyle="--", linewidth=1)
                ax.text(
                    x_node, y_node, f"{distance_m:.1f} m",
                    fontsize=2, color="black", alpha=0.2, ha="center", va="bottom",
                    bbox=dict(facecolor="white", alpha=0.2, edgecolor="none"),
                )

        # -------------------------------
        # Dynamic colorbar placement
        # -------------------------------
        if focus not in ["nodes", "plain"]:
            x_vals = [data["x"] for _, data in G_proj.nodes(data=True)]
            y_vals = [data["y"] for _, data in G_proj.nodes(data=True)]
            width, height = max(x_vals) - min(x_vals), max(y_vals) - min(y_vals)

            sm = cm.ScalarMappable(cmap=cmap, norm=norm)
            sm.set_array([])

            if height <= width:
                # Wide layout → colorbar on bottom
                cbar = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.05, pad=0.02)
            else:
                # Tall layout → colorbar on right
                cbar = fig.colorbar(sm, ax=ax, orientation="vertical", fraction=0.05, pad=0.02)

            cbar.ax.tick_params(labelsize=28)

        ax.set_title(f"{city}", fontsize=42)

        fig.subplots_adjust(left=0.025, right=0.975, top=0.975, bottom=0.025)
        ax.set_aspect('equal', adjustable='datalim')  # keep square axes
        fig.tight_layout()

        # -------------------------------
        # Save or show figure
        # -------------------------------
        if save_to_pdf:
            output_dir = "plots/osm/river-based/" if index is not None else "plots/osm/river-based/raw/"
            os.makedirs(output_dir, exist_ok=True)
            filename = f"{output_dir}{city.replace(' ', '_') if index is not None else instance_id.split('.')[0]}-{focus}.pdf"
            plt.savefig(filename, bbox_inches="tight", dpi=dpi)
            plt.close(fig)
            print(f"Saved file to {filename}")
        else:
            plt.show()


def vis_ex():
    Ix = Instance.from_example(raw=False,mode="all")
    ILP = ILPSolver(Ix, use_relax = False)
    ILP.solve()
    visualize_solution(Ix,ILP.solution,filename=f"pics/example_all_feas.pdf")


def main():
    vis_ex()
    for i in range(10):
        visualize_osm(index = i)

# ---------------------------------------------------

if __name__ == "__main__":
    main()
