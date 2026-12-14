"""
Delivery Scheduling and Cost Optimizer
--------------------------------------
Courier company / local retailer ke liye: deliveries ko vehicles me
capacity aur time-window ke mutabiq allocate karta hai.

Algorithm : Cheapest Insertion + 2-opt improvement (pure Python, koi library nahi)
Run       : python delivery_optimizer.py
Optional  : OR-Tools mojood ho to use bhi compare kar sakte hain (pip install ortools)
"""
import math
import csv
import io

# ------------------------------------------------------------------
# 1. DATA  (x, y = km coordinates; times = minutes since 9:00 AM)
# ------------------------------------------------------------------
DEPOT = (0, 0)

VEHICLES = [
    # name,     capacity_kg, cost_per_km (Rs), speed_kmph, shift_end_min
    ("Van-1",   120, 25, 30, 480),
    ("Van-2",   100, 22, 30, 480),
    ("Bike-1",   40, 10, 25, 480),
]

DELIVERIES_CSV = """id,customer,x,y,demand_kg,ready,due,service_min
D1,Ali Traders,4,6,20,0,120,10
D2,City Pharmacy,-3,7,10,30,150,5
D3,Noor Bakery,8,2,25,0,180,10
D4,Green Mart,-6,-4,30,60,240,15
D5,Star Electronics,2,-8,15,0,200,10
D6,Hina Boutique,9,9,12,90,300,5
D7,Royal Hotel,-8,5,35,0,160,15
D8,Book Corner,5,-5,8,120,360,5
D9,Metro Store,-2,-9,28,0,300,10
D10,Fresh Fruits,7,-1,18,0,140,5
D11,Medico Plus,-5,1,9,30,220,5
D12,Tech Zone,10,-6,22,150,420,10
"""

# ------------------------------------------------------------------
# 2. LOADING + VALIDATION
# ------------------------------------------------------------------
def load_deliveries(text):
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        d = {
            "id": r["id"], "customer": r["customer"],
            "x": float(r["x"]), "y": float(r["y"]),
            "demand": float(r["demand_kg"]),
            "ready": int(r["ready"]), "due": int(r["due"]),
            "service": int(r["service_min"]),
        }
        if d["demand"] <= 0 or d["due"] < d["ready"]:
            raise ValueError(f"Invalid data for {d['id']}")
        rows.append(d)
    return rows


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


# ------------------------------------------------------------------
# 3. ROUTE EVALUATION (capacity + time window check)
# ------------------------------------------------------------------
def evaluate(route, vehicle, deliveries):
    """Return (feasible, km, finish_time, schedule). route = list of delivery ids."""
    _, cap, _, speed, shift_end = vehicle
    pos, t, km, load = DEPOT, 0.0, 0.0, 0.0
    schedule = []
    for did in route:
        d = deliveries[did]
        load += d["demand"]
        if load > cap:
            return False, 0, 0, []
        leg = dist(pos, (d["x"], d["y"]))
        km += leg
        t += leg / speed * 60
        t = max(t, d["ready"])             # early aaye to wait
        if t > d["due"]:
            return False, 0, 0, []          # late = infeasible
        schedule.append((did, round(t), round(t + d["service"])))
        t += d["service"]
        pos = (d["x"], d["y"])
    back = dist(pos, DEPOT)
    km += back
    t += back / speed * 60
    if t > shift_end:
        return False, 0, 0, []
    return True, km, t, schedule


# ------------------------------------------------------------------
# 4. CONSTRUCTION: cheapest insertion
# ------------------------------------------------------------------
def build_routes(deliveries, vehicles):
    routes = {v[0]: [] for v in vehicles}
    vmap = {v[0]: v for v in vehicles}
    unassigned = []
    # Tight time-window wali deliveries pehle
    order = sorted(deliveries, key=lambda k: deliveries[k]["due"])
    for did in order:
        best = None  # (extra_cost, vehicle_name, position)
        for vn, route in routes.items():
            v = vmap[vn]
            base_km = evaluate(route, v, deliveries)[1]
            for pos in range(len(route) + 1):
                trial = route[:pos] + [did] + route[pos:]
                ok, km, _, _ = evaluate(trial, v, deliveries)
                if ok:
                    extra = (km - base_km) * v[2]
                    if best is None or extra < best[0]:
                        best = (extra, vn, pos)
        if best is None:
            unassigned.append(did)
        else:
            _, vn, pos = best
            routes[vn].insert(pos, did)
    return routes, unassigned


# ------------------------------------------------------------------
# 5. IMPROVEMENT: 2-opt (sirf feasible swaps)
# ------------------------------------------------------------------
def two_opt(route, vehicle, deliveries):
    best = route[:]
    ok, best_km, _, _ = evaluate(best, vehicle, deliveries)
    improved = True
    while improved and len(best) > 2:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                cand = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                ok, km, _, _ = evaluate(cand, vehicle, deliveries)
                if ok and km < best_km - 1e-9:
                    best, best_km, improved = cand, km, True
    return best


# ------------------------------------------------------------------
# 6. MAIN: optimize + report
# ------------------------------------------------------------------
def main():
    data = load_deliveries(DELIVERIES_CSV)
    deliveries = {d["id"]: d for d in data}
    vmap = {v[0]: v for v in VEHICLES}

    # Baseline: har delivery ke liye alag trip (depot -> customer -> depot)
    base_km = sum(2 * dist(DEPOT, (d["x"], d["y"])) for d in data)
    base_cost = base_km * 25   # Van-1 rate
    print("=" * 66)
    print(" DELIVERY SCHEDULING AND COST OPTIMIZER")
    print("=" * 66)
    print(f"Deliveries: {len(data)} | Vehicles: {len(VEHICLES)} | "
          f"Total load: {sum(d['demand'] for d in data):.0f} kg")

    routes, unassigned = build_routes(deliveries, VEHICLES)
    total_km = total_cost = 0.0
    late = 0   # time-window violate karne wali delivery assign hi nahi hoti
    for vn, route in routes.items():
        routes[vn] = two_opt(route, vmap[vn], deliveries)

    for vn, route in routes.items():
        v = vmap[vn]
        if not route:
            continue
        ok, km, fin, sched = evaluate(route, v, deliveries)
        load = sum(deliveries[i]["demand"] for i in route)
        cost = km * v[2]
        total_km += km
        total_cost += cost
        print(f"\n{vn}  (capacity {v[1]} kg, Rs {v[2]}/km)")
        print(f"  Load: {load:.0f} kg ({load / v[1] * 100:.0f}%)  "
              f"Distance: {km:.1f} km  Cost: Rs {cost:.0f}  Return: {fin:.0f} min")
        print(f"  {'Stop':<5}{'Customer':<18}{'Arrive':>7}{'Leave':>7}{'Window':>12}")
        for did, a, l in sched:
            d = deliveries[did]
            print(f"  {did:<5}{d['customer']:<18}{a:>7}{l:>7}"
                  f"{str(d['ready']) + '-' + str(d['due']):>12}")

    if unassigned:
        print("\nUNASSIGNED:", ", ".join(unassigned))

    saved_km = base_km - total_km
    saved_cost = base_cost - total_cost
    print("\n" + "-" * 66)
    print(" SUMMARY")
    print("-" * 66)
    print(f" Baseline (1 trip per delivery): {base_km:7.1f} km   Rs {base_cost:8.0f}")
    print(f" Optimized                     : {total_km:7.1f} km   Rs {total_cost:8.0f}")
    print(f" Saving                        : {saved_km:7.1f} km   Rs {saved_cost:8.0f}"
          f"  ({saved_km / base_km * 100:.0f}% km kam)")
    print(f" Late deliveries               : {late}  ({late / len(data) * 100:.0f}%)")
    print(f" Unassigned deliveries         : {len(unassigned)}")


if __name__ == "__main__":
    main()
