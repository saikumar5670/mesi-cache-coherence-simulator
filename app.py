import streamlit as st
import pandas as pd
import plotly.express as px
from mesi import MESISimulator

st.set_page_config(page_title="MESI Cache Coherence Simulator",
                   page_icon="🧠", layout="wide")

st.markdown("""
<style>
.main-title {font-size: 2.15rem; font-weight: 800; margin-bottom: 0;}
.sub-title {color: #8b95a5; margin-top: .25rem;}
.state-card {padding: 14px; border-radius: 12px; border: 1px solid rgba(128,128,128,.25);}
</style>
""", unsafe_allow_html=True)

if "sim" not in st.session_state:
    st.session_state.sim = MESISimulator()
if "last_result" not in st.session_state:
    st.session_state.last_result = "Ready. Choose a processor and operation."

sim = st.session_state.sim

st.markdown('<p class="main-title">🧠 Cache Coherence Simulator</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-title">Interactive multiprocessor cache simulation using the MESI protocol</p>', unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Simulation controls")
    processor = st.selectbox("Processor", sim.processor_names)
    address = st.selectbox("Memory address", list(sim.memory.keys()))
    operation = st.radio("Operation", ["Read", "Write"], horizontal=True)
    write_value = st.number_input("New value", value=100, step=1, disabled=(operation == "Read"))
    c1, c2 = st.columns(2)
    with c1:
        if st.button("▶ Execute", type="primary", use_container_width=True):
            try:
                if operation == "Read":
                    result = sim.read(processor, address)
                    st.session_state.last_result = f"{processor} read {address} = {result}"
                else:
                    sim.write(processor, address, int(write_value))
                    st.session_state.last_result = f"{processor} wrote {address} = {int(write_value)}"
            except ValueError as exc:
                st.session_state.last_result = str(exc)
    with c2:
        if st.button("↻ Reset", use_container_width=True):
            sim.reset()
            st.session_state.last_result = "Simulation reset. All cache lines are Invalid (not present)."
    if st.button("💾 Flush modified lines", use_container_width=True):
        sim.flush_all()
        st.session_state.last_result = "All Modified lines were written back to main memory."
    st.divider()
    st.caption("Protocol states")
    st.markdown("🟩 **M** – Modified  \n🟦 **E** – Exclusive  \n🟧 **S** – Shared  \n⬜ **I** – Invalid / not usable")

st.info(st.session_state.last_result)

# KPI cards
s = sim.stats
kpis = [
    ("Read operations", s["reads"]),
    ("Write operations", s["writes"]),
    ("Cache hits", s["read_hits"] + s["write_hits"]),
    ("Cache misses", s["read_misses"] + s["write_misses"]),
    ("Invalidations", s["invalidations"]),
    ("Bus transactions", s["bus_transactions"]),
]
cols = st.columns(6)
for col, (label, val) in zip(cols, kpis):
    col.metric(label, val)

st.subheader("🧩 Processor cache status")
cache_cols = st.columns(4)
state_colors = {"M": "#16a34a", "E": "#2563eb", "S": "#d97706", "I": "#64748b"}
for col, proc in zip(cache_cols, sim.processor_names):
    with col:
        st.markdown(f"**{proc}**")
        entries = sim.caches[proc]
        if not entries:
            st.caption("No cache lines loaded")
        for addr, line in entries.items():
            color = state_colors.get(line.state, "#64748b")
            st.markdown(
                f'<div class="state-card" style="border-left:6px solid {color};">'
                f'<b>{addr}</b> &nbsp; <span style="color:{color};font-weight:800;">{line.state}</span>'
                f'<br><span style="font-size:1.35rem;font-weight:700;">{line.value}</span>'
                f'</div>', unsafe_allow_html=True)
            st.write("")

left, right = st.columns([1.1, 1])
with left:
    st.subheader("🧠 Main memory")
    st.dataframe(pd.DataFrame(sim.memory_rows()), use_container_width=True, hide_index=True)
    st.caption("Main memory can temporarily lag behind a Modified cache line until a writeback/flush occurs.")
with right:
    st.subheader("📊 Cache state distribution")
    snapshot = sim.snapshot()
    if snapshot:
        state_df = pd.DataFrame(snapshot).groupby("State").size().reindex(["M", "E", "S"], fill_value=0).reset_index(name="Lines")
        state_df = state_df[state_df["Lines"] > 0]
        fig = px.pie(state_df, names="State", values="Lines", hole=.48,
                     color="State", color_discrete_map={"M":"#16a34a","E":"#2563eb","S":"#d97706"})
        fig.update_layout(margin=dict(t=10,b=10,l=10,r=10), legend_title_text="MESI state")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Perform a read or write to populate cache lines.")

st.subheader("🚌 Bus and protocol event log")
if sim.log:
    log_df = pd.DataFrame(sim.log).sort_values("step", ascending=False)
    st.dataframe(log_df, use_container_width=True, hide_index=True)
else:
    st.caption("No events yet. Execute a Read or Write operation to begin.")

st.subheader("📈 Operation statistics")
stats_df = pd.DataFrame({
    "Metric": ["Read hits", "Read misses", "Write hits", "Write misses", "Invalidations", "Writebacks"],
    "Count": [s["read_hits"], s["read_misses"], s["write_hits"], s["write_misses"],
              s["invalidations"], s["writebacks"]]
})
fig2 = px.bar(stats_df, x="Metric", y="Count", text="Count")
fig2.update_layout(margin=dict(t=15,b=10), yaxis_title="Count", xaxis_title="")
st.plotly_chart(fig2, use_container_width=True)

with st.expander("📘 How to demonstrate the MESI protocol"):
    st.markdown("""
    1. Select **P0**, address **X**, choose **Read**, and execute. P0 should enter **E**.
    2. Select **P1**, address **X**, choose **Read**, and execute. P0 and P1 should enter **S**.
    3. Select **P0**, choose **Write**, enter **200**, and execute. P0 should enter **M** and P1 should become **I**.
    4. Select **P1**, choose **Read**, and execute. P0's modified value is written back and both valid copies become **S** with value **200**.
    5. Click **Flush modified lines** to write any remaining modified cache data to main memory.
    """)
st.caption("Educational simulator: models a simplified snooping MESI system with one cache line per address and no eviction or timing model.")
