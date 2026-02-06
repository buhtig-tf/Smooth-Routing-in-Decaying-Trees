# Code for: "Smooth Routing in Decaying Trees"

This repository contains the code used in the experiments of:

> Till Fluschnik, Amela Pucic, Malte Renken, *Smooth Routing in Decaying Trees*, Proc. of 25th AAMAS, 2026.

It includes:
- Scripts to generate instances (star, path, OSM)
- Scripts to solve instances (optimal ILP and relaxed ILP)
- Scripts and data to reproduce all paper experiments

## Citation

```bibtex
@inproceedings{ifaamas/BBUZ3605,
  author       = {Till Fluschnik, Amela Pucic, Malte Renken},
  editor       = {C. Amato, L. Dennis, V. Mascardi, J. Thangarajah},
  title        = {Smooth Routing in Decaying Trees},
  booktitle    = {Proc. of 25th {AAMAS}},
  publisher    = {International Foundation for Autonomous Agents and Multiagent Systems},
  year         = {2026},
  doi          = {10.65109/BBUZ3605},
}
```

## Requirements


Recommended Python version: **Python 3.10**

Install dependencies:

```bash
pip install -r requirements.txt        # minimal dependencies
pip install -r requirements.lock       # exact versions for reproducibility
```

Note: Solving instances via ILP requires a Gurobi license. To exactly reproduce the paper’s results, use Gurobi v12.0.

## Setup and Run Experiments

Clone the repository (roughly 70 MB) and move to `experiments`

```bash
git clone https://github.com/buhtig-tf/Smooth-Routing-in-Decaying-Trees.git
cd Smooth-Routing-in-Decaying-Trees/experiments
```

Setup internal project structure

```bash
python3 setup_structure.py
```

Now, you can start to create instances matching those from the paper's experiments using

```bash
bash instance_creator.sh star     # for star instances
bash instance_creator.sh path     # for path instances
bash osm_instance_creator.sh      # for osm instances
```

You can also create different instances using `instance_creator.py` and `osm_instance_creator.py`, for example:

```bash
python3 instance_creator.py star --n 10 --p 2 --c 0.4 --d 0.6
```

generates a star instance with
- 10 vertices,
- 2 times n so 20 paths,
- each node capacity of 40% of the number of path containing it, and
- each edge's deadline is 60% of some small deadline every schedule would respect (see the paper for details).

In an analogous fashion it works for the path and osm instances; see `instance_creator.py` and `osm_instance_creator.py` for details.

Once instances are created, you can solve all instances in `instances/<category>`, where `<category>` is one of three categories `path/all/raw`, `star/all/raw`, and `osm/river-based/raw`
using

```bash
bash batch_run_all.sh
```

You can also solve all from only one category, for example

```bash
bash run_all.sh path/all/raw        # optimal via ILP
bash run_all_relax.sh path/all/raw  # via ILP relaxation
```

You can also solve a single specific instance, providing its full location and name, for example

```bash
python3 solve_instance.py instances/path/all/raw/I_08_050_010_100_066-0.json     # optimal via ILP
python3 solve_instance_relax.py instances/path/all/raw/I_08_050_010_100_066-0.json     # via ILP relaxation
```

All results are saved in `results/<category>`.

## Reproduce Paper Experiments

In folder `experiments`,
run

```bash
python3 setup_structure.py
python3 setup_files.py
```

to create the project's internal file structure and to extract all necessary instances and OSM models.
Note that the uncompressed size of all these instance files together is roughly 310 MB.
In case you want overwrite possibly already created instances with the same identifiers, run

```bash
python3 setup_files.py --overwrite
```

Run

```bash
bash batch_run_all.sh
```

to execute all (path, star, osm) experiments.
Note that further instances present in the respective folders will also be solved.

Create the tables and plots from the paper:

```bash
python3 generate_summary.py     # generates tables
python3 plotter.py              # generates analytic plots
python3 visualizer.py           # generates introductory example and illustrations for osm
```


## License

This repository is licensed under the MIT License. See the [LICENSE](LICENSE) file for full details.

---

© 2026 Till Fluschnik
