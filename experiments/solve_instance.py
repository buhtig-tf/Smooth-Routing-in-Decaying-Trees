# solve_instance.py

import os
import csv
import time
import argparse
import multiprocessing
from instance import Instance
from ilp import ILPSolver
import statistics

def none_to_empty_string(row, key):
    return(row[key] if row[key] is not None else "")

def run_solver(Ix, goal, mode, big_M, return_dict):
    """Wrapper to run ILPSolver and store result in return_dict atomically."""
    try:
        solver = ILPSolver(Ix, goal=goal, mode=mode, big_M=big_M)
        solver.solve()
        sesol = solver.to_sesolution()
        result = {
            "success": solver.status == 2 and sesol.verify_solution(),
            "big_M": big_M,
        }
        if result["success"]:
            result["sesol"] = sesol
            result["time"] = solver.time
        return_dict.update(result)
    except Exception as e:
        return_dict.update({
            "success": False,
            "big_M": big_M,
            "error": str(e),
        })


def choose_best_solver(Ix, goal, mode):
    """
    Run two solvers in parallel (big_M=True and big_M=False)
    and return the one that finishes first with a valid solution.
    """
    manager = multiprocessing.Manager()
    result_bigM = manager.dict()
    result_noM = manager.dict()

    Ix1 = Instance.from_file(Ix)
    Ix2 = Instance.from_file(Ix)

    p1 = multiprocessing.Process(target=run_solver, args=(Ix1, goal, mode, True, result_bigM))
    p2 = multiprocessing.Process(target=run_solver, args=(Ix2, goal, mode, False, result_noM))

    p1.start()
    p2.start()

    winner = None
    while True:
        if result_bigM.get("success"):
            winner = dict(result_bigM)
            if p2.is_alive():
                p2.terminate()
            break
        if result_noM.get("success"):
            winner = dict(result_noM)
            if p1.is_alive():
                p1.terminate()
            break
        if not (p1.is_alive() or p2.is_alive()):
            break  # Both finished but neither succeeded
        time.sleep(0.05)

    p1.join()
    p2.join()

    if not winner:
        print(f"[{os.path.basename(Ix)}] No valid solution found in parallel run.")
        return None, None

    print(f"[{os.path.basename(Ix)}] Winner solver: big_M={winner['big_M']}, time={winner['time']:.2f}s")
    return winner["big_M"], winner["time"]


def solve_instance(filepath, goal, mode, n_runs, write_feas = True):
    fname = os.path.basename(filepath)
    all_results = []
    the_sesol = None

    # -----------------------------
    # Choose best solver configuration in parallel
    # -----------------------------
    big_M_config, best_time = choose_best_solver(filepath, goal, mode)
    if big_M_config is None:
        print(f"[{fname}] No valid initial solution, aborting.")
        return

    #big_M_config, best_time = True, 0

    for run in range(n_runs):
        print(f"[{fname}] Run {run + 1}/{n_runs} with big-M: {big_M_config}")
        try:
            Ix = Instance.from_file(filepath)
            solver = ILPSolver(Ix, goal=goal, mode=mode, big_M = big_M_config)
            solver.solve()
            sesol = solver.to_sesolution()
            if solver.status == 2 and sesol.verify_solution():
                print(f"[{fname}] Solved in {sesol.time[0]:.4f} sec with deadline {sesol.values['dl']}")
                if run == 0:
                    the_sesol = sesol.copy()
                    if write_feas and ("raw" in Ix.ID()):
                        Ix.increase_deadline(addit = sesol.values['dl'])
                        new_id = Ix.ID().replace("raw", "feas")
                        Ix.set_instance_id(new_id)
                        Ix.write_to_file()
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
