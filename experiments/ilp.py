import gurobipy as gp
from gurobipy import GRB
#from gurobipy import abs_
import time
from colorama import Fore, Style
import numpy as np
from instance import Instance
from ilp_relax import ILPSolver_Relax, greedy_coloring

####################
#### BEGIN cls #####
####################

class ILPSolver:
    def __init__(self,
                 instance,
                 goal = "dl",
                 mode = "overlap",
                 initial = True,
                 big_M = False,
                 use_relax = False,
                 true_warm_start = False,
                 talkative = False):
        self.instance = instance
        self.model = None
        self.solution = {}
        self.status = None
        self.build_time = None
        self.solve_time = None
        self.time = None
        self.values = {}
        if goal in ['lat','gap','cap','dl']:
            self.goal = goal
        else:
            self.goal = 'lat'

        if mode in ["timestep", "overlap"]:
            self.mode = mode
        else:
            print(f"Mode '{mode}' not identified: Set to mode 'overlap'")
            self.mode = "overlap"

        self.talkative = talkative
        self.initial = initial
        self.big_M = big_M
        self.use_relax = use_relax
        self.true_warm_start = true_warm_start
        if not self.initial:
            self.use_relax = False
            self.true_warm_start = False

        if self.big_M:
            self.use_relax = True
            self.true_warm_start = True



        self.solver = "ilp-bigM" if self.big_M else "ilp-indic"

    def build_model(self, fix = {}):
        #
        Ix = self.instance

        if self.use_relax or self.big_M:
            ILP_relax = ILPSolver_Relax(Ix)
            ILP_relax.solve()
            print(f"Solved relaxed ILP in {ILP_relax.time:.2f} sec with deadline: {ILP_relax.values['dl']}")
            if (not self.true_warm_start) or self.big_M:
                sesol = ILP_relax.to_sesolution()

        self.model = gp.Model("SimevacILP")
        self.model.setParam('OutputFlag', False)
        ## Set Gurobi to use a single thread
        #self.model.setParam('Threads', 1)
        #
        #self.model.setParam(GRB.Param.PoolGap, 0.001)
        #self.model.setParam(GRB.Param.IntFeasTol, 1e-6) # default: 1e-5
        #self.model.setParam(GRB.Param.DualReductions, 0) # finer status (when status = 4)
        ##
        ## Check the followings by benchmarking whether or not to include
        ##
        #self.model.setParam("Presolve", 2)  # aggressive presolve
        #self.model.setParam("Cuts", 2)      # or 0 if cuts are unhelpful
        #self.model.setParam("Heuristics", 0.1)  # lower heuristics effort

        print(gp.__version__)

        V = Ix.V
        Adj = Ix.Adj
        c = Ix.c
        Rel = Ix.Rel
        trt = Ix.trt
        d = Ix.d
        Pset = Ix.Pset
        Vp = Ix.Vp
        V_star = Ix.V_star
        tau_set = Ix.tau_set
        U = Ix.U

        model = self.model

        # -----------------------
        # Variables
        # -----------------------
        x = {}
        dl = model.addVar(vtype=GRB.INTEGER, name="dl")
        lat = model.addVar(vtype=GRB.INTEGER, lb=0, name="lat")
        cap = model.addVar(vtype=GRB.INTEGER, lb=1, ub = max(c.values()), name=f"cap")
        gap = model.addVar(vtype=GRB.INTEGER, lb=0, name="gap")

        # -----------------------
        # When Variables get fixed
        # -----------------------
        relevant = {'dl': False, 'lat': False, 'cap': False, 'gap': False}
        relevant[self.goal] = True

        fix_items = fix.keys()

        if 'dl' in fix_items:
            model.addConstr(dl == fix['dl'], name=f"fix_dl")
            relevant['dl'] = True
        if 'lat' in fix_items:
            model.addConstr(lat == fix['lat'], name=f"fix_lat")
            relevant['lat'] = True
        if 'cap' in fix_items:
            model.addConstr(cap == fix['cap'], name=f"fix_cap")
            relevant['cap'] = True
        if 'gap' in fix_items:
            model.addConstr(gap == fix['gap'], name=f"fix_gap")
            relevant['gap'] = True

        # Before the loop
        pred_map = {}  # (P, v) → predecessor u
        succ_map = {}  # (P, v) → successor w
        start_values = {}
        paths_on_v = {}
        paths_on_v_set = {}
        arrival_times = {}
        max_lat = 0
        upper_M = 0
        better_M = 0
        for P in Pset:
            time = 1
            for i, (u, v) in enumerate(Rel[P]):
                if i == 0:
                    paths_on_v[u] = paths_on_v.get(u, 0) + 1
                    if u in paths_on_v_set:
                        paths_on_v_set[u].append(P)
                    else:
                        paths_on_v_set[u] = [P]

                paths_on_v[v] = paths_on_v.get(v, 0) + 1
                if v in paths_on_v_set:
                    paths_on_v_set[v].append(P)
                else:
                    paths_on_v_set[v] = [P]
                succ_map[P, u] = v
                pred_map[P, v] = u
                start_values[P, u, v] = time
                time += trt[u, v]

                if i == len(Rel[P]) - 1:
                    max_lat = max(time, max_lat)
                    upper_M += time
            arrival_times[P] = time

        paths_to_colors, colors_to_path = greedy_coloring(paths_on_v_set, Pset)

        for color, paths in colors_to_path.items():
            better_M += max(arrival_times[P] for P in paths)

        uncapacitated = True
        G = Ix.to_networkx()
        G = G.to_undirected()
        for v, val in paths_on_v.items():
            if len(list(G.neighbors(v))) <= 1:
                paths_on_v[v] = min(val,2)
            if c[v] < paths_on_v[v]:
                uncapacitated = False

        if uncapacitated:
            print(f"{Fore.CYAN}UNCAPACITATED!{Style.RESET_ALL}")

        Rel_set = {P: set(Rel[P]) for P in Pset}
        # -----------------------
        # Constraints
        # -----------------------
        if self.talkative:
            print("Setup Deadline & Monotonicity")
        for P in Pset:
            for (v, w) in Rel[P]:
                x[P, v, w] = model.addVar(vtype=GRB.INTEGER, lb=1, name=f"x_{P}_{v}_{w}")
                # Deadline
                if relevant['dl']:
                    model.addConstr(
                        x[P, v, w] + trt[v, w] <= d[v, w] + dl, #
                        name=f"deadline_{P}_{v}_{w}"
                    )
                else:
                    model.addConstr(
                        x[P, v, w] + trt[v, w] <= d[v, w], #
                        name=f"deadline_{P}_{v}_{w}"
                    )
                # Latest arrival time
                if relevant['lat']:
                    model.addConstr(x[P, v, w] + trt[v,w] <= lat, name=f"lat_{P}_{v}_{w}")
            # Monotonicity
            if len(Rel[P])>1:
                for (v, w) in Rel[P][1:]:
                    u = pred_map[P, v]
                    model.addConstr(
                        x[P, v, w] >= x[P, u, v] + trt[u, v],
                        name=f"monotonicity_{P}_{u}_{v}_{w}"
                    )



        if self.initial:
            if self.goal == "lat":
                lat.start = max_lat
            max_tdl = 1
            if self.talkative:
                print("Setup Initial")
            for (P, v, w), val in start_values.items():
                tdl = val - d[v,w]
                if tdl > max_tdl:
                    max_tdl = tdl
            if self.goal == "dl":
                if self.use_relax and not self.true_warm_start:
                    dl.start = int(sesol.values['dl'])
                else:
                    dl.start = max_tdl

        ## --------------------
        ## Temporal disjointness
        ## --------------------
        if self.talkative:
            print("Setup Temporal disjointness")
        edge_disjoint = True
        the_ub = max(1, max_lat) * len(Pset)
        the_lb = -the_ub
        for i, P in enumerate(Pset):
            for j in range(i + 1, len(Pset)):
                Pp = Pset[j]

                for (v, w) in Rel_set[P] & Rel_set[Pp]:
                    edge_disjoint = False

                    if relevant['gap']:
                        z = model.addVar(vtype=GRB.BINARY, name=f"z_{P}_{Pp}_{v}_{w}")
                        model.addGenConstrIndicator(z, True,  x[P, v, w] >= x[Pp, v, w] + 1 + gap, name=f"z1_{P}_{Pp}_{v}_{w}")
                        model.addGenConstrIndicator(z, False, x[Pp, v, w] >= x[P, v, w] + 1 + gap, name=f"z0_{P}_{Pp}_{v}_{w}")
                    else:
                        btrg = model.addVar(vtype=GRB.INTEGER, lb = 0,  ub = the_ub, name=f"btrg_{P}_{Pp}_{v}_{w}")
                        dff = model.addVar(vtype=GRB.INTEGER, lb= the_lb, ub = the_ub, name=f"dff_{P}_{Pp}_{v}_{w}")
                        model.addConstr(dff == x[P, v, w] - x[Pp, v, w], name=f"dff_{P}_{Pp}_{v}_{w}")
                        model.addGenConstrAbs(btrg, dff, name=f"z_{P}_{Pp}_{v}_{w}")
                        model.addConstr(btrg >= 1, name=f"zz_{P}_{Pp}_{v}_{w}")
                        #

                for (v, w) in Rel[P]:
                    if Adj[(v, w)] == 1 and (w, v) in Rel[Pp]:
                        edge_disjoint = False

                        if relevant['gap']:
                            z = model.addVar(vtype=GRB.BINARY, name=f"z_{P}_{Pp}_{v}_{w}_rev")
                            model.addGenConstrIndicator(z, True,  x[P, v, w] >= x[Pp, w, v] + trt[v, w] + gap, name=f"rev_z1_{P}_{Pp}_{v}_{w}")
                            model.addGenConstrIndicator(z, False, x[Pp, w, v] >= x[P, v, w] + trt[v, w] + gap, name=f"rev_z0_{P}_{Pp}_{v}_{w}")
                        else:
                            btrg = model.addVar(vtype=GRB.INTEGER, lb = 0, ub = the_ub, name=f"btrg_{P}_{v}_{w}_{Pp}_{w}_{v}")
                            dff = model.addVar(vtype=GRB.INTEGER, lb=the_lb,  ub = the_ub, name=f"dff_{P}_{v}_{w}_{Pp}_{w}_{v}")
                            model.addConstr(dff == x[P, v, w] - x[Pp, w, v], name=f"dff_{P}_{v}_{w}_{Pp}_{w}_{v}")
                            model.addGenConstrAbs(btrg, dff, name=f"z__{P}_{v}_{w}_{Pp}_{w}_{v}")
                            model.addConstr(btrg >= trt[v, w], name=f"zz_{P}_{v}_{w}_{Pp}_{w}_{v}")
                            #

        # Gap bounder if disjoint:
        if edge_disjoint:
            if self.goal == 'gap':
                model.addConstr(gap == U, name=f"gap_ub")
        ## --------------------
        ## Capacity constraints
        ## --------------------
        if not uncapacitated:
            if self.mode == "timestep":
                if self.talkative:
                    print("Setup Capacity constraints (time)")
                y, a, b = {}, {}, {}
                for P in Pset:
                    for v in Vp[P]:  # all vertices on path P
                        tau_range_v = range(1, tau_set[v] + 1)

                        # Add y, a, b variables
                        for t in tau_range_v:
                            y[P, v, t] = model.addVar(vtype=GRB.BINARY, name=f"y_{P}_{v}_{t}")
                            a[P, v, t] = model.addVar(vtype=GRB.BINARY, name=f"a_{P}_{v}_{t}")
                            b[P, v, t] = model.addVar(vtype=GRB.BINARY, name=f"b_{P}_{v}_{t}")
                            model.addConstr(y[P, v, t] == 1 - a[P, v, t] - b[P, v, t])

                        if v == Rel[P][0][0]:  # Start vertex
                            _, u = Rel[P][0]
                            for t in tau_range_v:
                                model.addConstr(a[P, v, t] * t <= x[P, v, u] - 1)
                                model.addConstr(b[P, v, t] * (tau_set[v] - t) <= tau_set[v] - x[P, v, u] - 1)
                            model.addConstr(gp.quicksum(a[P, v, t] for t in tau_range_v) == x[P, v, u] - 1)
                            model.addConstr(gp.quicksum(b[P, v, t] for t in tau_range_v) == tau_set[v] - x[P, v, u])

                        elif v == Rel[P][-1][1]:  # End vertex
                            u, _ = Rel[P][-1]
                            for t in tau_range_v:
                                model.addConstr(a[P, v, t] * t <= x[P, u, v] + trt[u, v] - 1)
                                model.addConstr(b[P, v, t] * (tau_set[v] - t) <= tau_set[v] - x[P, u, v] - trt[u, v] - 1)
                            model.addConstr(gp.quicksum(a[P, v, t] for t in tau_range_v) == x[P, u, v] + trt[u, v] - 1)
                            model.addConstr(gp.quicksum(b[P, v, t] for t in tau_range_v) == tau_set[v] - x[P, u, v] - trt[u, v])

                        else:  # Interior vertex
                            u = pred_map[P, v]
                            w = succ_map[P, v]
                            for t in tau_range_v:
                                model.addConstr(a[P, v, t] * t <= x[P, u, v] + trt[u, v] - 1)
                                model.addConstr(b[P, v, t] * (tau_set[v] - t) <= tau_set[v] - x[P, v, w] - 1)
                            model.addConstr(gp.quicksum(a[P, v, t] for t in tau_range_v) == x[P, u, v] + trt[u, v] - 1)
                            model.addConstr(gp.quicksum(b[P, v, t] for t in tau_range_v) == tau_set[v] - x[P, v, w])


                for v in c:
                    paths_at_v = [P for P in Pset if v in Vp[P]]
                    for t in range(1, tau_set[v] + 1):
                        model.addConstr(gp.quicksum(y[P, v, t] for P in paths_at_v) <= c[v])
                        if relevant["cap"]:
                            model.addConstr(gp.quicksum(y[P, v, t] for P in paths_at_v) <= cap)


            else:
                if self.talkative:
                    print("Setup Capacity constraints (overlap)")

                # M is sufficiently large:
                if self.big_M:
                    M = better_M


                def add_capacity_constraints_sweepline():
                    for v in c:
                        paths_at_v = [P for P in Pset if v in Vp[P]]
                        if not paths_at_v:
                            continue

                        max_load_v = model.addVar(vtype=GRB.INTEGER, lb = 0, ub = len(paths_at_v), name=f"maxload_{v}")

                        for P in paths_at_v:
                            # Time t_P is the reference time at which we test how many paths overlap at vertex v in path P
                            t_P_defined = False
                            if (P, v) in pred_map:
                                u = pred_map[P, v]
                                t_P = x[P, u, v] + trt[u, v]  # arrival
                                t_P_defined = True
                            elif (P, v) in succ_map:
                                w = succ_map[P, v]
                                t_P = x[P, v, w]  # departure (start vertex)
                                t_P_defined = True

                            if not t_P_defined:
                                continue  # skip if vertex is isolated (shouldn't happen)

                            active_vars = []
                            for Q in paths_at_v:
                                t_arr_defined = False
                                t_dep_defined = False

                                if (Q, v) in pred_map:
                                    u_Q = pred_map[Q, v]
                                    t_arr_Q = x[Q, u_Q, v] + trt[u_Q, v]
                                    t_arr_defined = True
                                if (Q, v) in succ_map:
                                    w_Q = succ_map[Q, v]
                                    t_dep_Q = x[Q, v, w_Q]
                                    t_dep_defined = True

                                # Handle corner cases by defining equal arrival and departure
                                if t_arr_defined and not t_dep_defined:
                                    t_dep_Q = t_arr_Q  # end vertex
                                elif not t_arr_defined and t_dep_defined:
                                    t_arr_Q = t_dep_Q  # start vertex
                                elif not t_arr_defined and not t_dep_defined:
                                    continue  # skip invalid

                                active = model.addVar(vtype=GRB.BINARY, name=f"active_{P}_{Q}_{v}")
                                active_vars.append(active)

                                before_arr = model.addVar(vtype=GRB.BINARY, name=f"before_{P}_{Q}_{v}")
                                after_dep = model.addVar(vtype=GRB.BINARY, name=f"after_{P}_{Q}_{v}")

                                if self.big_M:
                                    # Big-M constraints
                                    model.addConstr(t_P <= t_arr_Q - 1 + M*(1 - before_arr), name=f"before_ind_{P}_{Q}_{v}")
                                    model.addConstr(t_P >= t_dep_Q + 1 - M*(1 - after_dep), name=f"after_ind_{P}_{Q}_{v}")
                                    model.addConstr(before_arr + after_dep <= 1, name=f"act_logic_{P}_{Q}_{v}")
                                    model.addConstr(active == 1 - before_arr - after_dep, name=f"act_logic_{P}_{Q}_{v}")
                                else:
                                    # indicator constraints
                                    model.addGenConstrIndicator(before_arr, True, t_P <= t_arr_Q - 1, name=f"before_ind_{P}_{Q}_{v}")
                                    model.addGenConstrIndicator(after_dep, True, t_P >= t_dep_Q + 1, name=f"after_ind_{P}_{Q}_{v}")
                                    model.addConstr(before_arr + after_dep <= 1, name=f"act_logic_{P}_{Q}_{v}")
                                    model.addConstr(active == 1 - before_arr - after_dep, name=f"act_logic_{P}_{Q}_{v}")

                            model.addConstr(max_load_v >= gp.quicksum(active_vars), name=f"maxload_def_{P}_{v}")

                        model.addConstr(max_load_v <= c[v], name=f"cap_bound_{v}")
                        if relevant["cap"]:
                            model.addConstr(cap >= max_load_v, name=f"cap_link_{v}")

                add_capacity_constraints_sweepline()

        # true warm start
        if self.use_relax:
            if self.true_warm_start:
                relaxed_values = ILP_relax.full_solution
                for v in ILP_relax.model.getVars():
                    if v.VarName in relaxed_values:
                        v.Start = relaxed_values[v.VarName] # unrounded

        # -----------------------
        # Objective
        # -----------------------
        if self.talkative:
            print(f"Setup objective {self.goal}")
        if self.goal == "gap":
            model.setObjective(gap, GRB.MAXIMIZE)
        else:
            if self.goal == "cap":
                model.setObjective(cap, GRB.MINIMIZE)
            else:
                if self.goal == "lat":
                    model.setObjective(lat, GRB.MINIMIZE)
                else:
                    if self.goal == "dl":
                        model.setObjective(dl, GRB.MINIMIZE)

        # Save key variables
        self.vars = {'x': x, 'lat': lat, 'gap': gap, 'cap': cap, 'dl': dl}

    def solve(self, fix = {}):
        if self.talkative:
            print(f"Build")
        start = time.time()
        self.build_model(fix = fix)
        self.build_time = time.time() - start
        if self.talkative:
            print(f"Solve")
        start = time.time()
        self.model.optimize()
        self.solve_time = time.time() - start
        self.time = self.solve_time + self.build_time
        self.status = self.model.status

        if self.talkative:
            print(f"Store if optimal")
        if self.status == GRB.OPTIMAL:
            x = self.vars['x']
            for z in ['lat','gap','cap','dl']:
                self.values[z] = self.vars[z].X
            self.solution = {
                (P, v, w): int(x[P, v, w].X)
                for (P, v, w) in x
            }

    def to_sesolution(self):
        from sesolution import SESolution
        return SESolution(
            instance_id=self.instance.ID(),
            solution=self.solution,
            build_time=[self.build_time],
            solve_time=[self.solve_time],
            time=[self.time],
            values=self.values,
            solver=self.solver
        )

    def print_solution(self, mode="full"):
        if self.status == GRB.OPTIMAL:
            print(f"Solver: {self.values['dl']}")
            print(f"\nStatus: Optimal\nSolve Time: {self.solve_time:.4f} seconds")
            print(f"Build Time: {self.build_time:.4f} seconds")
            print(f"Time: {self.time:.4f} seconds")
            print(f"Gap: {self.values['gap']}")
            print(f"Latest Arrival time (lat): {self.values['lat']}")
            print(f"Minimum maximal capacity: {self.values['cap']}")
            print(f"Addition to deadline: {self.values['dl']}")
            if mode == "full":
                for P in self.instance.Pset:
                    print(f"\nPath {P}:")
                    for (v, w) in self.instance.Rel[P]:
                        print(f"  x[{P}, {v}->{w}] = {self.solution[P, v, w]}")
        else:
            print(f"\nStatus: {self.status}")
            print("No feasible solution found.")


####################
##### END cls ######
####################

if __name__ == "__main__":
    Ix = Instance.from_file("instances/star/all/raw/I_16_100_010_020_066-0.json")
    ILP = ILPSolver(Ix, big_M = True)
    ILP.solve()
    ILP.print_solution()
    sesol = ILP.to_sesolution()
    sesol.verify_solution()
