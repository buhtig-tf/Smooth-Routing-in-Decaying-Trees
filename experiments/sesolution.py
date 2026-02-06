import json

class SESolution:
    def __init__(self, instance_id,
                 solution=None,
                 build_time=None,
                 solve_time=None,
                 time=None,
                 values=None,
                 solver=None):
        self.instance_id = instance_id
        self.solution = solution if solution is not None else []  # list of (j, t)
        self.build_time = build_time if build_time is not None else []  # list of build times
        self.solve_time = solve_time if solve_time is not None else []  # list of solve times
        self.time = time if time is not None else []  # list of total times
        self.values = values if values is not None else {}
        self.solver = solver

    def __str__(self):
        lines = [f"Solution for instance: {self.instance_id}"]
        lines.append(
            f"Time {', '.join(map(str, self.time))} "
            f"({', '.join(map(str, self.build_time))} + {', '.join(map(str, self.solve_time))})"
        )
        for k, v in self.values.items():
            lines.append(f"{k}: {v}")
        return "\n".join(lines)

    def verify_solution(self):
        from instance import Instance
        I = Instance.from_file(f"instances/{self.instance_id}.json")
        return I.verify_solution(self)

    def to_json(self):
        data = {
            "instance_id": self.instance_id,
            "solution": [
                {"key": list(k), "value": v}
                for k, v in self.solution.items()
            ],
            "values": self.values,
            "build_time": self.build_time,
            "solve_time": self.solve_time,
            "time": self.time,
            "solver": self.solver
        }
        the_suffix = f"_{self.solver}"
        with open(f"results/{self.instance_id}{the_suffix}.json", 'w') as f:
            json.dump(data, f, indent=4)

    @classmethod
    def from_json(cls, filepath):
        with open(filepath, 'r') as f:
            data = json.load(f)
        return cls(
            instance_id=data.get("instance_id"),
            solution=data.get("solution"),
            build_time=data.get("build_time", []),
            solve_time=data.get("solve_time", []),
            time=data.get("time", []),
            values=data.get("values"),
            solver=data.get("solver")
        )

    def time_stats(self, mode=""):
        ##
        ## Return mean, median, and standard deviation of the specified time list.
        ##
        import statistics
        if mode == "build":
            times = self.build_time
        elif mode == "solve":
            times = self.solve_time
        else:
            times = self.time

        if not times:
            return None, None, None

        mean_val = statistics.mean(times)
        median_val = statistics.median(times)
        std_val = statistics.stdev(times) if len(times) > 1 else 0.0

        return mean_val, median_val, std_val

    def combine(self, other):
        """
        Combine another SESolution into this one by appending times.
        All other attributes must match.
        """
        assert isinstance(other, SESolution), "Can only combine with another SESolution"
        # Compare all relevant fields except time lists
        fields_to_check = ["instance_id", "solution", "values", "solver"]
        for field in fields_to_check:
            if getattr(self, field) != getattr(other, field):
                raise ValueError(f"Cannot combine: field '{field}' differs")

        # Append time lists (order-sensitive)
        self.build_time.extend(other.build_time)
        self.solve_time.extend(other.solve_time)
        self.time.extend(other.time)

    def copy(self):
        """
        Create a deep copy of this SESolution object.
        """
        import copy
        return copy.deepcopy(self)


####################
##### END cls ######
####################

if __name__ == "__main__":
    SESolution.from_json("results/path/")
