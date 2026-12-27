"""Quantity & cost calculations. Plain Python, no AI. Engr. Fazal Wazir."""
import math
import re

MIXC = ["1:1.5:3", "1:2:4", "1:3:6", "1:4:8"]
MIXM = ["1:3", "1:4", "1:5", "1:6"]

DEFAULT_S = {
    "mortar": "1:4", "plmix": "1:4", "plt": 0.5, "pccmix": "1:4:8", "pcct": 3.0, "exc": 0.5,
    "bl": 9.0, "bw": 4.5, "bh": 3.0, "jt": 0.375,
    "dryc": 1.54, "drym": 1.27, "bag": 1.25,
    "cover": 1.5, "lap": 40.0, "hook": 10.0,
    "wb": 5.0, "wc": 3.0, "ws": 5.0, "wa": 5.0, "wst": 5.0,
}
DEFAULT_R = {
    "cement": 1400.0, "sand": 100.0, "agg": 150.0, "brick": 18000.0, "steel": 270.0,
    "lexc": 8.0, "lconc": 60.0, "lmas": 100.0, "lpl": 30.0, "lst": 25.0,
}


def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else 0.0
    except (TypeError, ValueError):
        return 0.0


def expr(x):
    """Openings like '3*3*7+4*4*4'. Only digits and + - * / ( ) . are allowed."""
    s = str(x if x is not None else "").strip()
    if not s or s.lower() == "nan":
        return 0.0
    if not re.fullmatch(r"[0-9+\-*/(). ]+", s):
        return 0.0
    try:
        v = float(eval(s, {"__builtins__": {}}, {}))
        return v if math.isfinite(v) else 0.0
    except Exception:
        return 0.0


def _parts(mix):
    return [float(p) for p in str(mix).split(":")]


def conc(vol, mix, S):
    p = _parts(mix)
    tot = sum(p)
    dry = vol * S["dryc"]
    return dry * p[0] / tot / S["bag"], dry * p[1] / tot, dry * p[2] / tot


def mort(vol, mix, S):
    p = _parts(mix)
    tot = p[0] + p[1]
    dry = vol * S["drym"]
    return dry * p[0] / tot / S["bag"], dry * p[1] / tot, 0.0


def steel_pct(vol_cft, pct):
    return vol_cft * 0.0283168 * pct / 100 * 7850


def compute(tables, S, R):
    rows = []
    tot = dict(c=0.0, s=0.0, a=0.0, b=0.0, st=0.0)
    ex = conc_vol = mas_vol = pl_area = slab_area = 0.0
    col_main = col_tie = 0.0

    def push(el, unit, q, m=(0, 0, 0), bricks=0.0, st=0.0):
        rows.append(dict(Element=el, Qty=round(q, 1), Unit=unit, Cement_bags=m[0], Sand_cft=m[1],
                         Crush_cft=m[2], Bricks=bricks, Steel_kg=st))
        tot["c"] += m[0]; tot["s"] += m[1]; tot["a"] += m[2]; tot["b"] += bricks; tot["st"] += st

    def add(a, b):
        return (a[0] + b[0], a[1] + b[1], a[2] + b[2])

    # footings, excavation, PCC
    pcc_v = f_v = f_st = 0.0
    pcc = (0, 0, 0); fm = (0, 0, 0)
    for r in tables["foot"]:
        n, l, w, t = num(r.get("qty")), num(r.get("l")), num(r.get("w")), num(r.get("t")) / 12
        ex += n * (l + 2 * S["exc"]) * (w + 2 * S["exc"]) * num(r.get("dep"))
        pv = n * (l + 0.5) * (w + 0.5) * S["pcct"] / 12
        pcc_v += pv; pcc = add(pcc, conc(pv, S["pccmix"], S))
        v = n * l * w * t
        f_v += v; fm = add(fm, conc(v, r.get("mix", "1:2:4"), S)); f_st += steel_pct(v, num(r.get("st")))
    if ex > 0: push("Excavation", "cft", ex)
    if pcc_v > 0: push("PCC under footings", "cft", pcc_v, pcc); conc_vol += pcc_v
    if f_v > 0: push("Footings", "cft", f_v, fm, 0, f_st); conc_vol += f_v

    # columns: steel bar by bar
    c_v = c_st = 0.0; cm = (0, 0, 0)
    for r in tables["cols"]:
        n, b, h, ht = num(r.get("qty")), num(r.get("b")), num(r.get("h")), num(r.get("ht"))
        d, td, sp = num(r.get("dia")), num(r.get("td")), num(r.get("sp")) or 6
        v = n * b * h / 144 * ht
        c_v += v; cm = add(cm, conc(v, r.get("mix", "1:2:4"), S))
        lap_ft = S["lap"] * d / 25.4 / 12
        main = n * num(r.get("nb")) * (ht + lap_ft) * 0.3048 * d * d / 162.2
        tie_in = 2 * ((b - 2 * S["cover"]) + (h - 2 * S["cover"])) + 2 * S["hook"] * td / 25.4
        cnt = math.ceil(ht * 12 / sp - 1e-9) + 1
        tie = n * cnt * tie_in * 0.0254 * td * td / 162.2
        col_main += main; col_tie += tie; c_st += main + tie
    if c_v > 0: push("Columns", "cft", c_v, cm, 0, c_st); conc_vol += c_v

    # beams
    b_v = b_st = 0.0; bm = (0, 0, 0)
    for r in tables["beams"]:
        v = num(r.get("len")) * num(r.get("w")) / 12 * num(r.get("d")) / 12
        b_v += v; bm = add(bm, conc(v, r.get("mix", "1:2:4"), S)); b_st += steel_pct(v, num(r.get("st")))
    if b_v > 0: push("Beams", "cft", b_v, bm, 0, b_st); conc_vol += b_v

    # slabs
    s_v = s_st = 0.0; sm = (0, 0, 0)
    for r in tables["slabs"]:
        a = num(r.get("area")); v = a * num(r.get("t")) / 12
        s_v += v; slab_area += a
        sm = add(sm, conc(v, r.get("mix", "1:2:4"), S)); s_st += steel_pct(v, num(r.get("st")))
    if s_v > 0: push("Slabs", "cft", s_v, sm, 0, s_st); conc_vol += s_v

    # brick walls and plaster
    brick_cft = (S["bl"] + S["jt"]) * (S["bw"] + S["jt"]) * (S["bh"] + S["jt"]) / 1728
    brick_dry = S["bl"] * S["bw"] * S["bh"] / 1728
    w_v = w_b = 0.0; wm = (0, 0, 0); p_m = (0, 0, 0)
    wall_rows = []
    for r in tables["walls"]:
        net = max(0.0, num(r.get("len")) * num(r.get("ht")) - expr(r.get("open")))
        v = net * num(r.get("thk")) / 12
        nb = v / brick_cft if brick_cft > 0 else 0
        wet = max(0.0, v - nb * brick_dry)
        w_v += v; w_b += nb; wm = add(wm, mort(wet, S["mortar"], S))
        wall_rows.append({"Wall": r.get("name") or "Wall", "Thickness (in)": num(r.get("thk")),
                          "Net area (sq ft)": net, "Volume (cft)": v, "Bricks (net)": nb,
                          "Bricks (+wastage)": nb * (1 + S["wb"] / 100),
                          "Bricks per sq ft": nb / net if net else 0.0,
                          "Bricks cost (Rs)": nb * (1 + S["wb"] / 100) / 1000 * R["brick"]})
        pa = net * num(r.get("sides"))
        pl_area += pa; p_m = add(p_m, mort(pa * S["plt"] / 12, S["plmix"], S))
    if w_v > 0: push("Brickwork", "cft", w_v, wm, w_b); mas_vol += w_v
    if pl_area > 0: push("Plaster", "sq ft", pl_area, p_m)

    order = dict(
        c=math.ceil(tot["c"] * (1 + S["wc"] / 100) - 1e-9),
        s=tot["s"] * (1 + S["ws"] / 100),
        a=tot["a"] * (1 + S["wa"] / 100),
        b=math.ceil(tot["b"] * (1 + S["wb"] / 100) - 1e-9),
        st=tot["st"] * (1 + S["wst"] / 100),
    )
    costs = []

    def ci(name, q, unit, rate):
        costs.append(dict(Item=name, Qty=q, Unit=unit, Rate=rate, Amount=q * rate))

    ci("Cement", order["c"], "bags", R["cement"]); ci("Sand", order["s"], "cft", R["sand"])
    ci("Crush", order["a"], "cft", R["agg"]); ci("Bricks", order["b"] / 1000, "x1000", R["brick"])
    ci("Steel", order["st"], "kg", R["steel"])
    material = sum(c["Amount"] for c in costs)
    ci("Excavation labour", ex, "cft", R["lexc"]); ci("Concrete labour", conc_vol, "cft", R["lconc"])
    ci("Brickwork labour", mas_vol, "cft", R["lmas"]); ci("Plaster labour", pl_area, "sq ft", R["lpl"])
    ci("Steel fixing", tot["st"], "kg", R["lst"])
    for r in tables["other"]:
        q, rate = num(r.get("qty")), num(r.get("rate"))
        if q or rate:
            costs.append(dict(Item=r.get("name") or "Item", Qty=q, Unit=r.get("unit") or "", Rate=rate, Amount=q * rate))
    total = sum(c["Amount"] for c in costs)
    return dict(rows=rows, tot=tot, order=order, costs=costs, material=material, total=total,
                slab_area=slab_area, walls=wall_rows, col_main=col_main, col_tie=col_tie)


def report_text(res):
    o = res["order"]
    L = ["*Quantity estimate - Engr. Fazal Wazir*", "",
         f"Cement: {o['c']:,} bags", f"Sand: {o['s']:,.0f} cft", f"Crush: {o['a']:,.0f} cft",
         f"Bricks: {o['b']:,} nos", f"Steel: {o['st']:,.0f} kg ({o['st']/1000:.2f} tons)", "(all incl. wastage)", ""]
    for r in res["rows"]:
        line = f"{r['Element']}: {r['Qty']:,.1f} {r['Unit']}"
        if r["Cement_bags"]: line += f" | cement {r['Cement_bags']:,.1f} bags"
        if r["Bricks"]: line += f" | bricks {r['Bricks']:,.0f}"
        if r["Steel_kg"]: line += f" | steel {r['Steel_kg']:,.0f} kg"
        L.append(line)
    if res["walls"]:
        L += ["", "Bricks by wall:"]
        for w in res["walls"]:
            L.append(f"- {w['Wall']}: {w['Bricks (net)']:,.0f} nos net, {w['Bricks (+wastage)']:,.0f} with wastage")
        L.append(f"Total bricks: {o['b']:,} nos ({o['b']/1000:.2f} x 1000)")
    L += ["", f"Materials: Rs {res['material']:,.0f}", f"*Total cost: Rs {res['total']:,.0f}*"]
    return "\n".join(L)
