# solve_instance_relax.py

import os
import csv
import time
import argparse
import multiprocessing
from instance import Instance
from ilp_relax import ILPSolver_Relax
import statistics

def none_to_empty_string(row, key):
    return(row[key] if row[key] is not None else "")


def solve_instance(filepath, goal, mode, n_runs):
    fname = os.path.basename(filepath)
    all_results = []
    the_sesol = None


    for run in range(n_runs):
        print(f"[{fname}] Run {run + 1}/{n_runs}")
        try:
            Ix = Instance.from_file(filepath)
            solver = ILPSolver_Relax(Ix, goal=goal, mode=mode)
            solver.solve()
            sesol = solver.to_sesolution()
            if solver.status == 2:
                print(f"[{fname}] Solved in {sesol.time[0]:.4f} sec with deadline {sesol.values['dl']}")
                if run == 0:
                    the_sesol = sesol.copy()
                else:
                    the_sesol.combine(sesol)
            else:
                print(f"[{fname}] Not optimal or incorrect (solver status: {solver.status})")
        except Exception as e:
            print(f"[{fname}] Error - {e}")

    the_sesol.to_json()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("filepath")
    parser.add_argument("--goal", default="dl")
    parser.add_argument("--mode", default="overlap")
    parser.add_argument("--n_runs", type=int, default=5)
    args = parser.parse_args()

    solve_instance(
        args.filepath,
        args.goal,
        args.mode,
        args.n_runs
    )
