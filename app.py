"""Interactive live dashboard for India Million-Plus Cities Road Accident Data (2020)."""

from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA_FILE = Path(__file__).resolve().parent / "Regulatory Affairs of Road Accident Data 2020 India.csv"

OUTCOME_ACCIDENTS = "Total number of Accidents"
OUTCOME_KILLED = "Persons Killed"
OUTCOME_TOTAL_INJURED = "Total Injured"
OUTCOME_GRIEVOUS = "Greviously Injured"
OUTCOME_MINOR = "Minor Injury"

OUTCOME_DISPLAY = {
    OUTCOME_ACCIDENTS: "Total Accidents",
    OUTCOME_KILLED: "Persons Killed",
    OUTCOME_TOTAL_INJURED: "Total Injured",
    OUTCOME_GRIEVOUS: "Grievous Injuries",
    OUTCOME_MINOR: "Minor Injuries",
}

SEVERITY_COLORS = {
    "Persons Killed": "#DC2626",
    "Grievous Injuries": "#F59E0B",
    "Minor Injuries": "#0284C7",
    "Total Accidents": "#334155",
}


@st.cache_data
def load_data(path: Path) -> pd.DataFrame:
    """Load and clean the 2020 Indian road accident dataset."""
    df = pd.read_csv(path)
    df["Count"] = pd.to_numeric(df["Count"], errors="coerce").fillna(0.0)
    return df


def pivot_outcomes(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Pivot incident counts by outcome for a given grouping column and compute rates."""
    if df.empty:
        return pd.DataFrame(
            columns=[
                group_col,
                OUTCOME_ACCIDENTS,
                OUTCOME_KILLED,
                OUTCOME_GRIEVOUS,
                OUTCOME_MINOR,
                OUTCOME_TOTAL_INJURED,
                "Fatality Rate (%)",
                "Injury Rate (%)",
            ]
        )

    piv = df.pivot_table(
        index=group_col,
        columns="Outcome of Incident",
        values="Count",
        aggfunc="sum",
        fill_value=0.0,
    )

    for col in [OUTCOME_ACCIDENTS, OUTCOME_KILLED, OUTCOME_GRIEVOUS, OUTCOME_MINOR, OUTCOME_TOTAL_INJURED]:
        if col not in piv.columns:
            piv[col] = 0.0

    # Impacting Vehicle/Object omits 'Total Injured' rows in the source CSV.
    missing_total_inj = (piv[OUTCOME_TOTAL_INJURED] == 0) & (
        (piv[OUTCOME_GRIEVOUS] > 0) | (piv[OUTCOME_MINOR] > 0)
    )
    piv.loc[missing_total_inj, OUTCOME_TOTAL_INJURED] = (
        piv.loc[missing_total_inj, OUTCOME_GRIEVOUS] + piv.loc[missing_total_inj, OUTCOME_MINOR]
    )

    accidents = piv[OUTCOME_ACCIDENTS].replace(0, pd.NA)
    piv["Fatality Rate (%)"] = (piv[OUTCOME_KILLED] / accidents * 100).fillna(0.0).round(2)
    piv["Injury Rate (%)"] = (piv[OUTCOME_TOTAL_INJURED] / accidents * 100).fillna(0.0).round(2)

    piv = piv.reset_index().sort_values(OUTCOME_ACCIDENTS, ascending=False)
    return piv


def compute_kpis(df_lens: pd.DataFrame) -> dict[str, float]:
    """Compute non-double-counted KPI totals from a single cause-category slice."""
    totals = df_lens.groupby("Outcome of Incident")["Count"].sum()
    accidents = float(totals.get(OUTCOME_ACCIDENTS, 0.0))
    killed = float(totals.get(OUTCOME_KILLED, 0.0))
    grievous = float(totals.get(OUTCOME_GRIEVOUS, 0.0))
    minor = float(totals.get(OUTCOME_MINOR, 0.0))
    injured = float(totals.get(OUTCOME_TOTAL_INJURED, 0.0))
    if injured == 0.0 and (grievous > 0.0 or minor > 0.0):
        injured = grievous + minor

    fatality_rate = (killed / accidents * 100.0) if accidents > 0 else 0.0
    injury_rate = (injured / accidents * 100.0) if accidents > 0 else 0.0
    grievous_share = (grievous / injured * 100.0) if injured > 0 else 0.0

    return {
        "accidents": accidents,
        "killed": killed,
        "injured": injured,
        "grievous": grievous,
        "minor": minor,
        "fatality_rate": fatality_rate,
        "injury_rate": injury_rate,
        "grievous_share": grievous_share,
    }


def df_to_markdown_table(df: pd.DataFrame) -> str:
    """Format a small DataFrame as a GitHub-flavored Markdown table."""
    if df.empty:
        return "_No data_"
    headers = [str(col) for col in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in df.itertuples(index=False):
        cells = [
            f"{val:,.0f}" if isinstance(val, (int, float)) and float(val).is_integer()
            else f"{val:.2f}" if isinstance(val, float)
            else str(val)
            for val in row
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def build_summary_markdown(
    selected_cause: str,
    selected_cities: list[str],
    kpis: dict[str, float],
    city_df: pd.DataFrame,
    subcat_df: pd.DataFrame,
) -> str:
    """Generate a Markdown summary for the currently filtered dashboard view."""
    top_cities = city_df.head(5)[["Million Plus Cities", OUTCOME_ACCIDENTS, OUTCOME_KILLED, "Fatality Rate (%)"]]
    top_subcats = subcat_df.head(5)[["Cause Subcategory", OUTCOME_ACCIDENTS, OUTCOME_KILLED, "Fatality Rate (%)"]]
    city_scope = f"{len(selected_cities)} selected cities" if selected_cities else "All 50 Million-Plus Cities"

    lines = [
        "# Road Accident Analysis Summary (2020)",
        "",
        f"- **Classification Dimension:** `{selected_cause}`",
        f"- **Geographic Scope:** {city_scope}",
        f"- **Total Accidents:** {int(kpis['accidents']):,}",
        f"- **Persons Killed:** {int(kpis['killed']):,} ({kpis['fatality_rate']:.1f}% per accident)",
        f"- **Total Injured:** {int(kpis['injured']):,} ({kpis['injury_rate']:.1f}% per accident)",
        f"- **Grievous Injuries:** {int(kpis['grievous']):,}",
        f"- **Minor Injuries:** {int(kpis['minor']):,}",
        "",
        "## Top 5 Cities by Total Accidents",
        df_to_markdown_table(top_cities),
        "",
        f"## Top 5 Subcategories ({selected_cause})",
        df_to_markdown_table(top_subcats),
    ]
    return "\n".join(lines)


def inject_styles() -> None:
    """Apply clean dashboard card styling."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.9rem 1.1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        .lens-note {
            background-color: #EFF6FF;
            border-left: 4px solid #0284C7;
            padding: 0.65rem 0.95rem;
            border-radius: 6px;
            font-size: 0.9rem;
            color: #0F172A;
            margin-bottom: 1rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="India Road Accident Analytics (2020)",
        page_icon="🚦",
        layout="wide",
    )
    inject_styles()

    if not DATA_FILE.exists():
        st.error(f"Dataset not found at `{DATA_FILE}`.")
        st.stop()

    df = load_data(DATA_FILE)
    all_cities = sorted(df["Million Plus Cities"].unique().tolist())
    all_causes = sorted(df["Cause category"].unique().tolist())

    st.title("🚦 India Million-Plus Cities Road Accident Dashboard (2020)")
    st.caption(
        "Interactive analysis of 9,550 official records across 50 million-plus Indian cities, "
        "covering accident causes, subcategories, injury severity, and fatality risk."
    )

    with st.sidebar:
        st.header("Dashboard Controls")

        default_cause_idx = all_causes.index("Traffic Violation") if "Traffic Violation" in all_causes else 0
        selected_cause = st.selectbox(
            "Classification Dimension (Cause Category)",
            options=all_causes,
            index=default_cause_idx,
            help="Each cause category breaks down the same 58,736 total accidents across a different lens.",
        )

        subcats_for_cause = sorted(
            df.loc[df["Cause category"] == selected_cause, "Cause Subcategory"].unique().tolist()
        )
        selected_subcats = st.multiselect(
            "Filter Subcategories (optional)",
            options=subcats_for_cause,
            default=[],
            placeholder="All subcategories in dimension",
        )

        selected_cities = st.multiselect(
            "Filter Cities (optional)",
            options=all_cities,
            default=[],
            placeholder="All 50 cities",
        )

        top_n = st.slider("Top N Cities in Charts", min_value=5, max_value=len(all_cities), value=15, step=5)

        st.divider()
        st.markdown(
            "**Dataset Note:** Each of the 6 cause categories independently classifies the same "
            "58,736 accidents. Selecting one dimension avoids 6× double-counting."
        )

    df_lens = df[df["Cause category"] == selected_cause].copy()
    if selected_cities:
        df_lens = df_lens[df_lens["Million Plus Cities"].isin(selected_cities)]
    if selected_subcats:
        df_lens = df_lens[df_lens["Cause Subcategory"].isin(selected_subcats)]

    kpis = compute_kpis(df_lens)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Accidents", f"{int(kpis['accidents']):,}")
    c2.metric("Persons Killed", f"{int(kpis['killed']):,}", f"{kpis['fatality_rate']:.1f}% fatality rate", delta_color="inverse")
    c3.metric("Total Injured", f"{int(kpis['injured']):,}", f"{kpis['injury_rate']:.1f}% injury rate")
    c4.metric("Grievous Injuries", f"{int(kpis['grievous']):,}", f"{kpis['grievous_share']:.1f}% of injured")
    c5.metric("Minor Injuries", f"{int(kpis['minor']):,}")

    st.markdown(
        f"<div class='lens-note'><strong>Active Lens:</strong> {selected_cause} &nbsp;|&nbsp; "
        f"<strong>Cities:</strong> {len(selected_cities) if selected_cities else 50} &nbsp;|&nbsp; "
        f"<strong>Subcategories:</strong> {len(selected_subcats) if selected_subcats else len(subcats_for_cause)}</div>",
        unsafe_allow_html=True,
    )

    city_df = pivot_outcomes(df_lens, "Million Plus Cities")
    subcat_df = pivot_outcomes(df_lens, "Cause Subcategory")

    tab_overview, tab_causes, tab_matrix, tab_explorer = st.tabs(
        ["🏙️ City Rankings & Risk", "🔍 Causes & Severity", "🗺️ Cross-Category Matrix", "📄 Data Explorer"]
    )

    with tab_overview:
        col_left, col_right = st.columns([1.1, 1.0])

        with col_left:
            top_cities_df = city_df.head(top_n).sort_values(OUTCOME_ACCIDENTS, ascending=True)
            fig_cities = px.bar(
                top_cities_df,
                x=OUTCOME_ACCIDENTS,
                y="Million Plus Cities",
                orientation="h",
                color="Fatality Rate (%)",
                color_continuous_scale="YlOrRd",
                text=OUTCOME_ACCIDENTS,
                hover_data={
                    OUTCOME_KILLED: ":,.0f",
                    OUTCOME_TOTAL_INJURED: ":,.0f",
                    "Fatality Rate (%)": ":.2f",
                },
                title=f"Top {min(top_n, len(city_df))} Cities by Total Accidents",
            )
            fig_cities.update_traces(texttemplate="%{text:,.0f}", textposition="outside", cliponaxis=False)
            max_city_acc = top_cities_df[OUTCOME_ACCIDENTS].max() if not top_cities_df.empty else 0
            fig_cities.update_layout(
                height=max(420, min(top_n, len(city_df)) * 28 + 110),
                yaxis_title="",
                xaxis_title="Total Accidents",
                xaxis_range=[0, max_city_acc * 1.18] if max_city_acc > 0 else None,
                margin=dict(l=10, r=40, t=50, b=20),
            )
            st.plotly_chart(fig_cities, use_container_width=True)

        with col_right:
            scatter_df = city_df[city_df[OUTCOME_ACCIDENTS] > 0].copy()
            fig_scatter = px.scatter(
                scatter_df,
                x=OUTCOME_ACCIDENTS,
                y="Fatality Rate (%)",
                size=OUTCOME_KILLED,
                color="Injury Rate (%)",
                hover_name="Million Plus Cities",
                hover_data={
                    OUTCOME_ACCIDENTS: ":,.0f",
                    OUTCOME_KILLED: ":,.0f",
                    OUTCOME_TOTAL_INJURED: ":,.0f",
                    "Fatality Rate (%)": ":.2f",
                },
                color_continuous_scale="Blues",
                title="City Risk Matrix: Accident Volume vs. Fatality Rate",
            )
            if not scatter_df.empty:
                fig_scatter.add_hline(
                    y=kpis["fatality_rate"],
                    line_dash="dash",
                    line_color="#DC2626",
                    annotation_text=f"Avg Fatality Rate ({kpis['fatality_rate']:.1f}%)",
                )
            fig_scatter.update_layout(
                height=520,
                xaxis_title="Total Accidents",
                yaxis_title="Fatality Rate (%)",
                margin=dict(l=10, r=20, t=50, b=20),
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

        st.subheader("City-Level Breakdown Table")
        display_city = city_df.rename(columns={k: v for k, v in OUTCOME_DISPLAY.items()})
        st.dataframe(display_city, use_container_width=True, hide_index=True)

    with tab_causes:
        col_a, col_b = st.columns(2)

        with col_a:
            melted = subcat_df.melt(
                id_vars=["Cause Subcategory"],
                value_vars=[OUTCOME_KILLED, OUTCOME_GRIEVOUS, OUTCOME_MINOR],
                var_name="Outcome",
                value_name="Count",
            )
            melted["Outcome"] = melted["Outcome"].map(OUTCOME_DISPLAY)
            fig_sub_stack = px.bar(
                melted,
                x="Cause Subcategory",
                y="Count",
                color="Outcome",
                barmode="stack",
                color_discrete_map=SEVERITY_COLORS,
                title=f"Severity Breakdown by Subcategory ({selected_cause})",
            )
            fig_sub_stack.update_layout(
                height=460,
                xaxis_title="",
                yaxis_title="Incident / Person Count",
                xaxis_tickangle=-25,
                margin=dict(l=10, r=10, t=50, b=40),
            )
            st.plotly_chart(fig_sub_stack, use_container_width=True)

        with col_b:
            rate_df = subcat_df[subcat_df[OUTCOME_ACCIDENTS] > 0].sort_values("Fatality Rate (%)", ascending=True)
            fig_rate = px.bar(
                rate_df,
                x="Fatality Rate (%)",
                y="Cause Subcategory",
                orientation="h",
                color="Fatality Rate (%)",
                color_continuous_scale="Reds",
                text="Fatality Rate (%)",
                hover_data={OUTCOME_ACCIDENTS: ":,.0f", OUTCOME_KILLED: ":,.0f"},
                title=f"Fatality Rate (%) by Subcategory ({selected_cause})",
            )
            fig_rate.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False)
            fig_rate.add_vline(
                x=kpis["fatality_rate"],
                line_dash="dash",
                line_color="#0F172A",
                annotation_text=f"Overall {kpis['fatality_rate']:.1f}%",
            )
            max_rate = rate_df["Fatality Rate (%)"].max() if not rate_df.empty else 0
            fig_rate.update_layout(
                height=460,
                yaxis_title="",
                xaxis_title="Fatality Rate (%)",
                xaxis_range=[0, max(max_rate * 1.25, kpis["fatality_rate"] * 1.25)] if max_rate > 0 else None,
                coloraxis_showscale=False,
                margin=dict(l=10, r=40, t=50, b=20),
            )
            st.plotly_chart(fig_rate, use_container_width=True)

        tree_df = df_lens[df_lens["Outcome of Incident"] == OUTCOME_ACCIDENTS]
        tree_df = tree_df[tree_df["Count"] > 0]
        if not tree_df.empty:
            fig_tree = px.treemap(
                tree_df,
                path=["Cause Subcategory", "Million Plus Cities"],
                values="Count",
                color="Count",
                color_continuous_scale="Tealgrn",
                title=f"Treemap: {selected_cause} Subcategories Across Cities",
            )
            fig_tree.update_layout(height=520, margin=dict(l=10, r=10, t=50, b=10))
            st.plotly_chart(fig_tree, use_container_width=True)

    with tab_matrix:
        top_city_names = city_df.head(top_n)["Million Plus Cities"].tolist()
        heat_src = df_lens[
            (df_lens["Outcome of Incident"] == OUTCOME_ACCIDENTS)
            & (df_lens["Million Plus Cities"].isin(top_city_names))
        ]
        heat_piv = heat_src.pivot_table(
            index="Million Plus Cities",
            columns="Cause Subcategory",
            values="Count",
            aggfunc="sum",
            fill_value=0.0,
        )
        if not heat_piv.empty:
            heat_piv = heat_piv.loc[heat_piv.sum(axis=1).sort_values(ascending=False).index]
            fig_heat = px.imshow(
                heat_piv,
                text_auto=".0f",
                aspect="auto",
                color_continuous_scale="YlGnBu",
                title=f"Heatmap: Top {len(heat_piv)} Cities vs. {selected_cause} Subcategories (Total Accidents)",
            )
            fig_heat.update_layout(
                height=max(420, len(heat_piv) * 28 + 120),
                xaxis_title="Cause Subcategory",
                yaxis_title="City",
                margin=dict(l=10, r=10, t=50, b=30),
            )
            st.plotly_chart(fig_heat, use_container_width=True)

        st.subheader("All 6 Cause Dimensions — Leading Contributors")
        dim_df = df.copy()
        if selected_cities:
            dim_df = dim_df[dim_df["Million Plus Cities"].isin(selected_cities)]
        dim_acc = dim_df[dim_df["Outcome of Incident"] == OUTCOME_ACCIDENTS]
        dim_summary = (
            dim_acc.groupby(["Cause category", "Cause Subcategory"], as_index=False)["Count"]
            .sum()
            .sort_values(["Cause category", "Count"], ascending=[True, False])
        )
        dim_top = dim_summary.groupby("Cause category", as_index=False).first()
        dim_totals = dim_summary.groupby("Cause category", as_index=False)["Count"].sum().rename(
            columns={"Count": "Dimension Total"}
        )
        dim_merged = dim_top.merge(dim_totals, on="Cause category")
        dim_merged["Share of Dimension (%)"] = (
            dim_merged["Count"] / dim_merged["Dimension Total"].replace(0, pd.NA) * 100
        ).fillna(0.0).round(2)
        dim_merged = dim_merged.rename(
            columns={
                "Cause category": "Cause Dimension",
                "Cause Subcategory": "Top Subcategory",
                "Count": "Top Subcategory Accidents",
            }
        ).sort_values("Share of Dimension (%)", ascending=False)
        st.dataframe(dim_merged, use_container_width=True, hide_index=True)

    with tab_explorer:
        st.subheader("Raw & Filtered Records Explorer")
        outcomes_available = sorted(df["Outcome of Incident"].unique().tolist())
        exp_col1, exp_col2 = st.columns(2)
        with exp_col1:
            exp_outcomes = st.multiselect(
                "Outcome of Incident",
                options=outcomes_available,
                default=outcomes_available,
            )
        with exp_col2:
            min_count = st.number_input("Minimum Incident Count", min_value=0, value=0, step=10)

        explorer_df = df_lens[
            (df_lens["Outcome of Incident"].isin(exp_outcomes)) & (df_lens["Count"] >= min_count)
        ].sort_values("Count", ascending=False)

        st.write(f"Showing **{len(explorer_df):,}** matching records.")
        st.dataframe(explorer_df, use_container_width=True, hide_index=True)

        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                label="Download Filtered CSV",
                data=explorer_df.to_csv(index=False).encode("utf-8"),
                file_name="road_accidents_filtered_2020.csv",
                mime="text/csv",
            )
        with dl2:
            summary_md = build_summary_markdown(selected_cause, selected_cities, kpis, city_df, subcat_df)
            st.download_button(
                label="Download Summary Report (Markdown)",
                data=summary_md.encode("utf-8"),
                file_name="accident_analysis_summary.md",
                mime="text/markdown",
            )


if __name__ == "__main__":
    main()
