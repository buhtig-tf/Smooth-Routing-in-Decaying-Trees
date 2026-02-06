import math
import json
import networkx as nx
from colorama import Fore, Style
from sesolution import SESolution

class Instance:
    ##
    ## Mixed graph with traversal times, deadlines d, vertex capacities c,
    ## a set of named paths.
    ##
    def __init__(self,
                 V, c, Adj, trt, d,
                 instance_id: str = "", # ("osm"/"star"/"path"/..., x)
                 paths = None,
                 Pset = None,
                 Rel = None):
        self.V = V  # list of vertex labels
        self.c = c  # dict: vertex -> capacity
        self.Adj = Adj  # dict: (u,v) -> 1 (undirected) or -1 (directed)
        self.trt = trt  # traversal times: dict (u,v) -> time
        self.d = d  # deadlines: dict (u,v) -> deadline
        self.instance_id = instance_id

        if paths is not None:
            self.paths = paths
        else:
            paths_dict = {}
            for path_name, edges in Rel.items():
                if edges:
                    start_vertex = edges[0][0]
                    end_vertex = edges[-1][1]
                    paths_dict[path_name] = (start_vertex, end_vertex)
                else:
                    paths_dict[path_name] = (None, None)
            self.paths = paths_dict

        self.Pset = Pset if Pset is not None else list(self.paths.keys())
        self._validate_inputs()

        if Rel is None:
            self.Rel = {p: self._gen_rel_for_path(start, end) for p, (start, end) in self.paths.items()}
        else:
            self.Rel = Rel

        self.Vp = {}
        self.Vs = {}
        self.Vt = {}
        self.V_star = {}
        for P in self.Pset:
            edges = self.Rel[P]
            vertices = [edges[0][0]] + [w for (_, w) in edges] if edges else [self.paths[P][0]]
            self.Vp[P] = set(vertices)
            self.V_star[P] = set(vertices[1:-1])
            self.Vs[P] = vertices[0]
            self.Vt[P] = vertices[-1]

        self.U = max(self.d.values())
        self._compute_tau_set()


    def _compute_tau_set(self):
        self.tau_set = {v: 0 for v in self.V}
        for (u, v), deadline in self.d.items():
            if u in self.tau_set:
                self.tau_set[u] = max(self.tau_set[u], deadline + 1)
            if v in self.tau_set:
                self.tau_set[v] = max(self.tau_set[v], deadline + 1)


    def _validate_inputs(self):
        # Validate adjacency dictionary
        for (u, v), val in self.Adj.items():
            if u not in self.V or v not in self.V:
                raise ValueError(f"Adjacency references undefined vertex: ({u}, {v})")
            if val not in (1, -1):
                raise ValueError(f"Invalid adjacency value {val} for edge ({u}, {v}); must be 1 or -1")

            reverse = self.Adj.get((v, u))
            if val == 1:
                if reverse != 1:
                    raise ValueError(f"Undirected edge ({u}, {v}) must have symmetric entry: ({v}, {u}) = 1")
            elif val == -1:
                if reverse == 1:
                    raise ValueError(f"Cannot mix directed and undirected edges: ({u}, {v}) = -1, ({v}, {u}) = 1")

        for u, v in list(self.trt.keys()) + list(self.d.keys()):
            if u not in self.V or v not in self.V:
                raise ValueError(f"Edge ({u}, {v}) references undefined vertex.")

        for pname, (start, end) in self.paths.items():
            if start not in self.V or end not in self.V:
                raise ValueError(f"Path {pname} references undefined vertex: {start}, {end}.")

        for v in self.V:
            if v not in self.c:
                raise ValueError(f"Missing capacity for vertex: {v}")

    def _gen_rel_for_path(self, start: str, end: str):
        G = nx.DiGraph()
        for (u, v), val in self.Adj.items():
            if val == 1 or val == -1:
                G.add_edge(u, v)

        try:
            shortest_path = nx.shortest_path(G, source=start, target=end)
        except nx.NetworkXNoPath:
            return []  # no path found

        # Convert path of vertices to list of edges
        rel_edges = [(shortest_path[i], shortest_path[i+1]) for i in range(len(shortest_path) - 1)]
        return rel_edges

    def set_instance_id(self, instance_id):
        self.instance_id = instance_id

    def ID(self):
        return self.instance_id

    def increase_capacity(self, factor = 2, addit = None):
        for vertex, cap in self.c.items():
            if addit:
                self.c[vertex] = cap + math.ceil(addit)
            else:
                self.c[vertex] = math.ceil(cap * factor)

    def increase_deadline(self, factor = 2, addit = None):
        for (u, v), dl in self.d.items():
            if addit:
                self.d[(u, v)] = dl + math.ceil(addit)
            else:
                self.d[(u, v)] = math.ceil(dl * factor)
        self.U = max(self.d.values())
        self._compute_tau_set()

    def to_networkx(self):
        G = nx.DiGraph()
        for v in self.V:
            G.add_node(v, capacity=self.c[v])
        for (u, v), t in self.trt.items():
            G.add_edge(u, v, time=t, deadline=self.d.get((u, v), float('inf')))
        return G

    def __repr__(self):
        return (f"Instance with {len(self.V)} vertices, {len(self.Adj)} edges\n"
                f"{len(self.Pset)} paths, max deadline U = {self.U}")

    def rreduce1(self):
        # Collect all edges and vertices used in any path in Pset
        edges_in_paths = set()
        vertices_in_paths = set()

        for p in self.Pset:
            edges = self.Rel.get(p, [])
            for u, v in edges:
                edges_in_paths.add((u, v))
                if self.Adj[(u,v)] == 1:
                     edges_in_paths.add((v,u))
                vertices_in_paths.add(u)
                vertices_in_paths.add(v)

        # Update vertices list and capacities
        self.V = [v for v in self.V if v in vertices_in_paths]
        self.c = {v: cap for v, cap in self.c.items() if v in vertices_in_paths}

        # Filter adjacency, traversal times, deadlines to keep only edges in paths
        self.Adj = {e: val for e, val in self.Adj.items() if e in edges_in_paths}
        self.trt = {e: val for e, val in self.trt.items() if e in edges_in_paths}
        self.d = {e: val for e, val in self.d.items() if e in edges_in_paths}

        ## Update Vp and V_star for each path
        #for p in self.Pset:
            #edges = self.Rel.get(p, [])
            #if edges:
                #vertices = [edges[0][0]] + [w for (_, w) in edges]
            #else:
                #vertices = []
            #self.Vp[p] = set(vertices)
            #self.V_star[p] = set(vertices[1:-1]) if len(vertices) > 2 else set()

        # Update max deadline U and tau_set
        if self.d:
            self.U = max(self.d.values())
            self._compute_tau_set()
        else:
            # No edges remain, set to zero or empty
            print("All edges deleted")
            self.U = 0
            self.tau_set = []
            return False
        return True

    #
    def rreduce2(self):
        # Precompute paths using each edge
        edge_to_paths = {}
        for p in self.Pset:
            edges = self.Rel.get(p, [])
            for e in edges:
                edge_to_paths.setdefault(e, set()).add(p)
                # If undirected edge, add reverse as well if exists
                if self.Adj.get(e, 0) == 1:
                    rev = (e[1], e[0])
                    edge_to_paths.setdefault(rev, set()).add(p)

        # Precompute paths using each vertex
        vertex_to_paths = {}
        for p in self.Pset:
            vertices = self.Vp.get(p, set())
            for v in vertices:
                vertex_to_paths.setdefault(v, set()).add(p)

        # List of paths to remove
        paths_to_remove = []

        for p in self.Pset:
            edges = self.Rel.get(p, [])
            vertices = self.Vp.get(p, set())

            # Condition 1: all edges on P are used only by P
            if all(len(edge_to_paths.get(e, set())) == 1 and p in edge_to_paths.get(e, set()) for e in edges):
                # Condition 2: for each vertex v in P, c[v] >= number of paths containing v
                if all(self.c.get(v, 0) >= len(vertex_to_paths.get(v, set())) for v in vertices):
                    paths_to_remove.append(p)

        dl_to_add = 0
        for p in paths_to_remove:
            rel = self.Rel[p]
            total_tr_time = 1
            for (u, v) in rel:
                tr_time = self.trt[(u, v)]
                start_time = total_tr_time
                total_tr_time = start_time + tr_time
                deadline = self.d[(u, v)]

                # Edge-level deadline violation
                dl_to_add = max(dl_to_add,  start_time + tr_time - deadline)

        # Remove paths that satisfy the rule
        for p in paths_to_remove:
            self.Pset.remove(p)
            self.Rel.pop(p, None)
            self.paths.pop(p, None)
            self.Vp.pop(p, None)
            self.V_star.pop(p, None)

        # Optionally, you might want to clean vertices and edges no longer used by any path
        # by calling self.rreduce1() after this, or a similar cleanup.
        #if paths_to_remove:
        if self.rreduce1():
            return dl_to_add
        else:
            return -1


    def verify_solution(self,
                        sol: SESolution,
                        verbose=False, reduced=False):
        ##
        ##Verifies a solution from the ILP model. `solution` must be a dict of the form: {(P, u, v): time}
        ##
        from collections import defaultdict

        solution = sol.solution
        add_d = sol.values["dl"]

        # 1. Check time feasibility and deadlines
        for P in self.Pset:
            rel = self.Rel[P]
            total_tr_time = 1
            for (u, v) in rel:
                key = (P, u, v)
                tr_time = self.trt[(u, v)]
                if key not in solution:
                    if reduced:
                        start_time = total_tr_time
                        solution[(P, u, v)] = start_time
                        total_tr_time = start_time + tr_time
                    else:
                        print(f"Missing time for path {P} on edge ({u},{v})")
                        return False
                else:
                    start_time = solution[key]

                deadline = add_d + self.d[(u, v)]

                # Edge-level deadline violation
                if start_time + tr_time > deadline + 1e-6:
                    print(f"Deadline violated: {P}, edge ({u},{v}), time={start_time} plus tr_time={tr_time}, deadline={deadline}")
                    return False

        # 2. Reconstruct arrival and departure times for each vertex per path
        events_at_v = defaultdict(list)  # v -> list of (time, delta) events

        for P in self.Pset:
            rel = self.Rel[P]
            s = self.Vs[P]
            t = self.Vt[P]

            for i, (u, v) in enumerate(rel):
                t_arr = solution[(P, u, v)] + self.trt[(u, v)]
                if i + 1 < len(rel):
                    next_u, next_v = rel[i+1]
                    t_dep = solution[(P, v, next_v)]
                else:
                    t_dep = t_arr  # last node, no departure

                # Handle start vertex
                if i == 0 and s == u:
                    dep_time = solution[(P, u, v)]
                    events_at_v[s].append((dep_time, +1))
                    events_at_v[s].append((dep_time+1, -1))

                # Intermediate vertex logic
                if v in self.V_star[P]:
                    events_at_v[v].append((t_arr, +1))
                    events_at_v[v].append((t_dep+1, -1))

                # Handle end vertex
                if i == len(rel) - 1 and v == t:
                    events_at_v[t].append((t_arr, +1))
                    events_at_v[t].append((t_arr+1, -1))


        # 3. Check capacities at each vertex
        for v in self.V:
            timeline = events_at_v.get(v, [])
            if not timeline:
                continue
            # Sort by time, -1 events before +1 at same time
            timeline.sort(key=lambda x: (x[0], x[1]))

            count = 0
            max_count = 0
            for t, delta in timeline:
                count += delta
                max_count = max(max_count, count)
            if max_count > self.c[v]:
                print(f"Capacity violation at {v}: used {max_count}, limit {self.c[v]}")
                return False
            elif verbose:
                print(f"Vertex {v}: max load = {max_count}")

        print(f"{Fore.GREEN}Solution verified.{Style.RESET_ALL}")
        return True


    @classmethod
    def from_example(cls, raw=True, mode="both"):
        V = ['v1', 'v2', 'v3', 'v4', 'v5', 'v6']
        c = {'v1': 1, 'v2': 2, 'v3': 3, 'v4': 2, 'v5': 2, 'v6': 1}

        Adj = {
            ('v1', 'v2'): 1, ('v2', 'v1'): 1,
            ('v2', 'v3'): -1, ('v3', 'v2'): -1,
            ('v3', 'v4'): 1, ('v4', 'v3'): 1,
            ('v4', 'v5'): -1, ('v5', 'v4'): -1,
            ('v5', 'v6'): 1, ('v6', 'v5'): 1
        }
        if mode=="all":
            Adj.pop(('v2','v1'), None)
            Adj[('v1', 'v2')] = -1
            Adj.pop(('v6','v5'), None)
            Adj[('v5', 'v6')] = -1

        trt = {
            ('v1','v2'): 1, ('v2','v1'): 1,
            ('v2','v3'): 2, ('v3','v2'): 1,
            ('v3','v4'): 2, ('v4','v3'): 2,
            ('v4','v5'): 1, ('v5','v4'): 3,
            ('v5','v6'): 1, ('v6','v5'): 1
        }
        if mode=="all":
            trt.pop(('v2','v1'), None)
            trt.pop(('v6','v5'), None)


        x = 3 if raw else 0 #-10
        d = {
            ('v1','v2'): 9-x, ('v2','v1'): 9-x,
            ('v2','v3'): 9-x, ('v3','v2'): 8-x,
            ('v3','v4'): 14-x, ('v4','v3'): 14-x,
            ('v4','v5'): 11-x, ('v5','v4'): 6-x,
            ('v5','v6'): 7-x, ('v6','v5'): 7-x
        }
        if mode=="all":
            d.pop(('v2','v1'), None)
            d.pop(('v6','v5'), None)

        paths = {
            'P1': ('v1', 'v5'),
            'P2': ('v1', 'v4'),
            'P3': ('v3', 'v6'),
            'P4': ('v5', 'v1'),
            'P5': ('v1', 'v5'),
            'P6': ('v2', 'v6'),
            'P7': ('v6', 'v3'),
            'P8': ('v3', 'v1'),
            'P9': ('v4', 'v6'),
            'P10': ('v1', 'v4')
        }
        if mode=="all":
            paths['P4'] = ('v5','v2')
            paths['P7'] = ('v5','v3')
            paths['P8'] = ('v3','v2')


        instance_id = f"example_{mode}_raw" if raw else f"example_{mode}_feas"

        return cls(V, c, Adj, trt, d, instance_id, paths)


    def write_to_file(self):
        def edge_dict_to_listkey(d):
            return {json.dumps([u, v]): val for (u, v), val in d.items()}

        def rel_to_list(rel):
            return {p: [[u, v] for (u, v) in edge_list] for p, edge_list in rel.items()}

        def vertex_dict_to_keystr(d):
            return {json.dumps(k): v for k, v in d.items()}

        with open(f"instances/{self.instance_id}.json", 'w') as f:
            json.dump({
                'V': self.V,
                'c': vertex_dict_to_keystr(self.c),
                'Adj': edge_dict_to_listkey(self.Adj),
                'trt': edge_dict_to_listkey(self.trt),
                'd': edge_dict_to_listkey(self.d),
                'instance_id': self.instance_id,
                'paths': self.paths,
                'Pset': self.Pset,
                'Rel': rel_to_list(self.Rel)
            }, f, indent=2)


    @classmethod
    def from_file(cls, filename):
        def listkey_dict(d):
            return {tuple(json.loads(k)): v for k, v in d.items()}

        def rel_from_list(rel):
            return {p: [tuple(e) for e in edge_list] for p, edge_list in rel.items()}

        def vertex_dict_from_keystr(d):
            return {json.loads(k): v for k, v in d.items()}

        with open(filename, 'r') as f:
            data = json.load(f)

        V = data['V']
        c = vertex_dict_from_keystr(data['c'])
        Adj = listkey_dict(data['Adj'])
        trt = listkey_dict(data['trt'])
        d = listkey_dict(data['d'])
        instance_id = data['instance_id']
        paths = data.get('paths')
        Pset = data.get('Pset')
        Rel = rel_from_list(data['Rel']) if 'Rel' in data else None

        return cls(V, c, Adj, trt, d, instance_id, paths, Pset, Rel)




if __name__ == "__main__":
    Ix = Instance.from_example(mode = "all")
    print(Ix)
    Ix.write_to_file()
    Ix = Instance.from_file("instances/example_all_raw.json")
    print(Ix)
    G = Ix.to_networkx()
    nx.draw(G, with_labels=True)
