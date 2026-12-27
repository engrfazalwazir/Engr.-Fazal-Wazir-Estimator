import math
import urllib.parse

import pandas as pd
import streamlit as st

from report_pdf import build_pdf
from calc import DEFAULT_R, DEFAULT_S, MIXC, MIXM, compute, report_text

st.set_page_config(page_title="Engr. Fazal Wazir Estimator", page_icon="🏗️", layout="wide")

st.markdown(
    """
<style>#MainMenu{visibility:hidden}footer{visibility:hidden}[data-testid="stToolbar"]{display:none}</style>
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
    load("blank")
data = st.session_state["data"]
ver = st.session_state["ver"]

# ---------------- fixed settings and rates (owner only) ----------------
# Users never see or change these. Rates come from Streamlit Secrets ([rates] section), so they are not in the GitHub code.
S = dict(DEFAULT_S)
R = dict(DEFAULT_R)
try:
    R.update({k: float(v) for k, v in dict(st.secrets["rates"]).items() if k in R})
except Exception:
    pass

# ---------------- mode: quick (customers) or detailed (engineer, PIN) ----------------
def get_pin():
    try:
        return str(st.secrets["pin"])
    except Exception:
        return ""


PIN = get_pin()
pro = False
if PIN:
    with st.expander("Engineer login"):
        entered = st.text_input("PIN", type="password", key="pin_in")
        pro = entered == PIN
        if entered and not pro:
            st.error("Wrong PIN.")
mode = "Quick estimate"
if pro:
    mode = st.radio("Mode", ["Quick estimate", "Detailed (engineer)"], horizontal=True)

note = None
if mode == "Quick estimate":
    st.subheader("Answer 5 simple questions")
    q1, q2 = st.columns(2)
    L = q1.number_input("Building length (ft)", 10.0, 200.0, 45.0, 1.0)
    W = q2.number_input("Building width (ft)", 10.0, 200.0, 25.0, 1.0)
    q3, q4 = st.columns(2)
    floors = int(q3.selectbox("Number of floors", [1, 2, 3], index=0))
    rooms = int(q4.number_input("Rooms on one floor (with kitchen and baths)", 1, 30, 6))
    plaster = st.checkbox("Include plaster on walls", value=True)
    ht = 10.0
    nx, ny = math.ceil(L / 13), math.ceil(W / 13)
    ncol = (nx + 1) * (ny + 1)
    beam_len = (ny + 1) * L + (nx + 1) * W
    fsz = 4.0 + 0.5 * (floors - 1)
    tables = {
        "foot": [dict(name="Footing", qty=ncol, l=fsz, w=fsz, t=12, dep=4, mix="1:2:4", st=0.8)],
        "cols": [dict(name="Column", qty=ncol * floors, b=9, h=12, ht=ht, mix="1:2:4", nb=6, dia=16, td=8, sp=6)],
        "beams": [dict(name="Plinth beam", len=beam_len, w=9, d=12, mix="1:2:4", st=1.5),
                  dict(name="Floor/roof beams", len=beam_len * floors, w=9, d=15, mix="1:2:4", st=1.5)],
        "slabs": [dict(name="Slabs", area=L * W * floors, t=5, mix="1:2:4", st=0.8)],
        "walls": [dict(name="External wall 9 in", len=2 * (L + W) * floors, ht=ht, thk="9",
                       open=f"{floors}*(3*7)+{rooms * floors}*(4*4)", sides="2" if plaster else "0"),
                  dict(name="Internal wall 4.5 in", len=rooms * 12 * floors, ht=ht, thk="4.5",
                       open=f"{rooms * floors}*(3*7)", sides="2" if plaster else "0")],
        "other": [],
    }
    note = f"Quick estimate for a {L:g} x {W:g} ft building, {floors} floor(s), {rooms} rooms per floor."
    st.caption("This is a quick estimate with standard sizes. For an exact estimate from your drawings, "
               "contact Engr. Fazal Wazir: civil.engr.fazal@outlook.com")
else:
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

st.markdown("**Quantity of each item**")
if res["rows"]:
    bd = pd.DataFrame(res["rows"]).round(1)
    t = res["tot"]
    bd.loc[len(bd)] = ["Order quantity", None, "", o["c"], o["s"], o["a"], o["b"], o["st"]]
    st.dataframe(bd.round(1), width="stretch", hide_index=True)
else:
    st.info("Add footings, columns, beams, slabs or walls above.")

st.markdown("**Bricks (number of bricks)**")
if res["walls"]:
    bw = pd.DataFrame(res["walls"]).round(1)
    tb = res["tot"]["b"]
    st.dataframe(bw, width="stretch", hide_index=True)
    b1, b2, b3, b4 = st.columns(4)
    b1.metric("Bricks net", f"{tb:,.0f} nos")
    b2.metric("Bricks to order (with wastage)", f"{o['b']:,} nos")
    b3.metric("In thousands (x1000)", f"{o['b'] / 1000:,.2f}")
    b4.metric("Bricks cost", f"Rs {o['b'] / 1000 * R['brick']:,.0f}")
else:
    st.info("Add brick walls above to see the number of bricks.")

st.markdown("**Cost sheet**")
cs = pd.DataFrame([c for c in res["costs"] if c["Qty"] or c["Amount"]])
if not cs.empty:
    st.dataframe(cs.drop(columns=["Rate"]).round(2), width="stretch", hide_index=True)
st.write(f"Materials: **Rs {res['material']:,.0f}**  |  Grand total: **Rs {res['total']:,.0f}**")
st.caption("Estimate only. Final quantities depend on drawings and site conditions.")

rep = report_text(res)
st.download_button("📄 Download PDF report", data=build_pdf(res, note), file_name="Engr-Fazal-Wazir-Estimate.pdf",
                   mime="application/pdf")
st.link_button("📲 Send report on WhatsApp", "https://wa.me/?text=" + urllib.parse.quote(rep))
with st.expander("Report text (copy)"):
    st.code(rep, language=None)

st.caption("Engr. Fazal Wazir · Quantity estimator")
