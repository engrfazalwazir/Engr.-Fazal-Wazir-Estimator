import urllib.parse

import pandas as pd
import streamlit as st

from calc import DEFAULT_R, DEFAULT_S, MIXC, MIXM, compute, report_text

st.set_page_config(page_title="Engr. Fazal Wazir Estimator", page_icon="🏗️", layout="wide")

st.markdown(
    """
<div style="background:#0e5a8a;color:#fff;padding:16px 20px;border-bottom:4px solid #d4560f;border-radius:4px">
<div style="font-size:30px;font-weight:700;letter-spacing:1px;text-transform:uppercase">Engr. Fazal Wazir</div>
<div style="opacity:.9">Civil quantity &amp; cost estimator: cement, sand, crush, bricks, steel</div>
</div>""",
    unsafe_allow_html=True,
)

# ---------------- sample data ----------------
SAMPLE = {
    "foot": [dict(name="F1", qty=12, l=4.0, w=4.0, t=12.0, dep=4.0, mix="1:2:4", st=0.8)],
    "cols": [dict(name="C1", qty=12, b=9.0, h=12.0, ht=10.0, mix="1:2:4", nb=6, dia=16.0, td=8.0, sp=6.0)],
    "beams": [dict(name="Plinth beam", len=140.0, w=9.0, d=12.0, mix="1:2:4", st=1.5),
              dict(name="Roof beam", len=140.0, w=9.0, d=15.0, mix="1:2:4", st=1.5)],
    "slabs": [dict(name="Roof slab", area=800.0, t=5.0, mix="1:2:4", st=0.8)],
    "walls": [dict(name="External 9 in", len=140.0, ht=10.0, thk="9", open="1*(3*7)+4*(4*4)", sides="2"),
              dict(name="Internal 4.5 in", len=90.0, ht=10.0, thk="4.5", open="5*(3*7)", sides="2")],
    "other": [dict(name="Floor tiles", qty=750.0, unit="sq ft", rate=160.0)],
}
EMPTY_COLS = {
    "foot": ["name", "qty", "l", "w", "t", "dep", "mix", "st"],
    "cols": ["name", "qty", "b", "h", "ht", "mix", "nb", "dia", "td", "sp"],
    "beams": ["name", "len", "w", "d", "mix", "st"],
    "slabs": ["name", "area", "t", "mix", "st"],
    "walls": ["name", "len", "ht", "thk", "open", "sides"],
    "other": ["name", "qty", "unit", "rate"],
}


def load(kind):
    st.session_state["data"] = {k: pd.DataFrame(v, columns=EMPTY_COLS[k]) for k, v in SAMPLE.items()} if kind == "sample" \
        else {k: pd.DataFrame(columns=c) for k, c in EMPTY_COLS.items()}
    st.session_state["ver"] = st.session_state.get("ver", 0) + 1


if "data" not in st.session_state:
    load("sample")
data = st.session_state["data"]
ver = st.session_state["ver"]

# ---------------- sidebar: settings + rates ----------------
with st.sidebar:
    st.header("Project")
    c1, c2 = st.columns(2)
    if c1.button("Sample house"):
        load("sample"); st.rerun()
    if c2.button("Start blank"):
        load("blank"); st.rerun()
    marla = st.number_input("Plot size (marla)", 0.0, 1000.0, 5.0, 0.5)
    msize = st.number_input("Sq ft per marla", 100.0, 400.0, 272.25)
    st.caption(f"Plot area: {marla * msize:,.0f} sq ft")

    with st.expander("Settings & wastage"):
        S = dict(DEFAULT_S)
        S["mortar"] = st.selectbox("Brickwork mortar", MIXM, index=1)
        S["plmix"] = st.selectbox("Plaster mortar", MIXM, index=1)
        S["plt"] = st.number_input("Plaster thickness (in)", 0.1, 2.0, 0.5)
        S["pccmix"] = st.selectbox("PCC mix", MIXC, index=3)
        S["pcct"] = st.number_input("PCC thickness (in)", 1.0, 12.0, 3.0)
        S["exc"] = st.number_input("Working space each side (ft)", 0.0, 3.0, 0.5)
        S["bl"] = st.number_input("Brick length (in)", 5.0, 14.0, 9.0)
        S["bw"] = st.number_input("Brick width (in)", 2.0, 8.0, 4.5)
        S["bh"] = st.number_input("Brick height (in)", 1.0, 6.0, 3.0)
        S["jt"] = st.number_input("Mortar joint (in)", 0.0, 1.0, 0.375)
        S["dryc"] = st.number_input("Concrete dry factor", 1.2, 1.8, 1.54)
        S["drym"] = st.number_input("Mortar dry factor", 1.0, 1.6, 1.27)
        S["bag"] = st.number_input("Cement bag (cft)", 1.0, 1.5, 1.25)
        S["cover"] = st.number_input("Column cover (in)", 0.5, 3.0, 1.5)
        S["lap"] = st.number_input("Lap length (x bar dia)", 20.0, 80.0, 40.0)
        S["hook"] = st.number_input("Tie hook (x tie dia)", 4.0, 20.0, 10.0)
        S["wb"] = st.number_input("Brick wastage %", 0.0, 20.0, 5.0)
        S["wc"] = st.number_input("Cement wastage %", 0.0, 20.0, 3.0)
        S["ws"] = st.number_input("Sand wastage %", 0.0, 20.0, 5.0)
        S["wa"] = st.number_input("Crush wastage %", 0.0, 20.0, 5.0)
        S["wst"] = st.number_input("Steel wastage %", 0.0, 20.0, 5.0)

    with st.expander("Rates (Rs) - sample values, change them", expanded=True):
        R = dict(DEFAULT_R)
        R["cement"] = st.number_input("Cement (per bag)", 0.0, value=1400.0)
        R["sand"] = st.number_input("Sand (per cft)", 0.0, value=100.0)
        R["agg"] = st.number_input("Crush (per cft)", 0.0, value=150.0)
        R["brick"] = st.number_input("Bricks (per 1000)", 0.0, value=18000.0)
        R["steel"] = st.number_input("Steel (per kg)", 0.0, value=270.0)
        R["lexc"] = st.number_input("Excavation labour (per cft)", 0.0, value=8.0)
        R["lconc"] = st.number_input("Concrete labour (per cft)", 0.0, value=60.0)
        R["lmas"] = st.number_input("Brickwork labour (per cft)", 0.0, value=100.0)
        R["lpl"] = st.number_input("Plaster labour (per sq ft)", 0.0, value=30.0)
        R["lst"] = st.number_input("Steel fixing (per kg)", 0.0, value=25.0)

# ---------------- input tabs ----------------
st.subheader("Enter your quantities")
tabs = st.tabs(["Footings", "Columns", "Beams", "Slabs", "Walls & plaster", "Other items"])
N = st.column_config.NumberColumn
T = st.column_config.TextColumn
MIX = st.column_config.SelectboxColumn("Mix", options=MIXC, default="1:2:4", required=True)


def editor(key, cfg, help_text):
    st.caption(help_text)
    df = st.data_editor(data[key], num_rows="dynamic", width="stretch",
                        column_config=cfg, key=f"ed-{key}-{ver}", hide_index=True)
    data[key] = df
    return df


with tabs[0]:
    editor("foot", {"name": T("Name"), "qty": N("Nos", min_value=0, default=1), "l": N("Length (ft)", min_value=0),
                    "w": N("Width (ft)", min_value=0), "t": N("Thickness (in)", min_value=0, default=12),
                    "dep": N("Excavation depth (ft)", min_value=0, default=4), "mix": MIX,
                    "st": N("Steel % of concrete", min_value=0, default=0.8)},
           "Isolated footings. Excavation and PCC come from the same size. Add rows with the + at the bottom.")
with tabs[1]:
    editor("cols", {"name": T("Name"), "qty": N("Nos", min_value=0, default=1), "b": N("Width (in)", min_value=0, default=9),
                    "h": N("Depth (in)", min_value=0, default=12), "ht": N("Height (ft)", min_value=0, default=10),
                    "mix": MIX, "nb": N("Main bars", min_value=0, default=6), "dia": N("Bar dia (mm)", min_value=0, default=16),
                    "td": N("Tie dia (mm)", min_value=0, default=8), "sp": N("Tie spacing (in)", min_value=1, default=6)},
           "Column steel is exact: main bars with lap, and ties counted from spacing.")
with tabs[2]:
    editor("beams", {"name": T("Name"), "len": N("Total length (ft)", min_value=0), "w": N("Width (in)", min_value=0, default=9),
                     "d": N("Depth (in)", min_value=0, default=15), "mix": MIX,
                     "st": N("Steel % of concrete", min_value=0, default=1.5)},
           "Total running length of each beam type (plinth, roof, lintel).")
with tabs[3]:
    editor("slabs", {"name": T("Name"), "area": N("Area (sq ft)", min_value=0), "t": N("Thickness (in)", min_value=0, default=5),
                     "mix": MIX, "st": N("Steel % of concrete", min_value=0, default=0.8)},
           "Roof or floor slab. For exact steel use your bar bending schedule.")
with tabs[4]:
    editor("walls", {"name": T("Name"), "len": N("Length (ft)", min_value=0), "ht": N("Height (ft)", min_value=0, default=10),
                     "thk": st.column_config.SelectboxColumn("Thickness (in)", options=["4.5", "9", "13.5"], default="9", required=True),
                     "open": T("Openings sq ft (sums allowed, e.g. 3*3*7+4*4*4)", default="0"),
                     "sides": st.column_config.SelectboxColumn("Plaster sides", options=["0", "1", "2"], default="2", required=True)},
           "Running length of each wall type. Openings are subtracted from the wall area.")
with tabs[5]:
    editor("other", {"name": T("Item"), "qty": N("Quantity", min_value=0), "unit": T("Unit", default="sq ft"),
                     "rate": N("Rate (Rs)", min_value=0)}, "Tiles, paint, doors, electrical: quantity times rate.")

# ---------------- calculate ----------------
tables = {k: v.fillna("").to_dict("records") for k, v in data.items()}
for k in ("foot", "cols", "beams", "slabs"):
    for r in tables[k]:
        if not r.get("mix"):
            r["mix"] = "1:2:4"
for r in tables["walls"]:
    r["thk"] = r.get("thk") or "9"
    r["sides"] = r.get("sides") or "2"
res = compute(tables, S, R)
o = res["order"]

st.divider()
st.subheader("Result")
st.metric("Total cost", f"Rs {res['total']:,.0f}",
          f"Rs {res['total'] / res['slab_area']:,.0f} per sq ft of slab area" if res["slab_area"] else "Add a slab to see rate per sq ft",
          delta_color="off")
m = st.columns(5)
m[0].metric("Cement", f"{o['c']:,}", "bags (50 kg)", delta_color="off")
m[1].metric("Sand", f"{o['s']:,.0f}", "cft", delta_color="off")
m[2].metric("Crush", f"{o['a']:,.0f}", "cft", delta_color="off")
m[3].metric("Bricks", f"{o['b']:,}", "nos", delta_color="off")
m[4].metric("Steel", f"{o['st']:,.0f}", f"kg ({o['st'] / 1000:.2f} tons)", delta_color="off")
st.caption("All quantities include wastage.")

st.markdown("**Material breakdown (net, before wastage)**")
if res["rows"]:
    bd = pd.DataFrame(res["rows"]).round(1)
    t = res["tot"]
    bd.loc[len(bd)] = ["Net total", None, "", t["c"], t["s"], t["a"], t["b"], t["st"]]
    bd.loc[len(bd)] = ["Order quantity", None, "", o["c"], o["s"], o["a"], o["b"], o["st"]]
    st.dataframe(bd.round(1), width="stretch", hide_index=True)
else:
    st.info("Add footings, columns, beams, slabs or walls above.")

st.markdown("**Bricks (number of bricks)**")
if res["walls"]:
    bw = pd.DataFrame(res["walls"]).round(1)
    tb = res["tot"]["b"]
    st.dataframe(bw, width="stretch", hide_index=True)
    b1, b2, b3 = st.columns(3)
    b1.metric("Bricks net", f"{tb:,.0f} nos")
    b2.metric("Bricks to order (with wastage)", f"{o['b']:,} nos")
    b3.metric("In thousands (x1000)", f"{o['b'] / 1000:,.2f}")
else:
    st.info("Add brick walls above to see the number of bricks.")

st.markdown("**Cost sheet**")
cs = pd.DataFrame([c for c in res["costs"] if c["Qty"] or c["Amount"]])
if not cs.empty:
    st.dataframe(cs.round(2), width="stretch", hide_index=True)
st.write(f"Materials: **Rs {res['material']:,.0f}**  |  Grand total: **Rs {res['total']:,.0f}**")

rep = report_text(res)
st.link_button("📲 Send report on WhatsApp", "https://wa.me/?text=" + urllib.parse.quote(rep))
with st.expander("Report text (copy)"):
    st.code(rep, language=None)

with st.expander("How the numbers are worked out"):
    st.markdown(
        "- **Concrete:** dry volume = wet volume × 1.54; cement, sand, crush shared in the mix ratio; 1 bag = 1.25 cft.\n"
        "- **Bricks:** wall volume ÷ volume of one brick with joint. Mortar = wall volume − bricks without joint, × 1.27.\n"
        "- **Plaster:** plastered area × thickness, same mortar rule.\n"
        "- **Column steel:** main bars (height + lap) and ties (perimeter inside cover + hooks, count from spacing), weight = d²/162 kg per m.\n"
        "- **Footing, beam, slab steel:** % of concrete volume × 7850 kg/m³. Replace with your bar bending schedule for an exact figure.\n"
        "- Rates are sample values. Quantities are only as exact as your drawings and inputs, so verify before ordering."
    )
st.caption("Engr. Fazal Wazir · Quantity estimator")
