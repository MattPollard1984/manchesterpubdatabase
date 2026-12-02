import os
import pandas as pd
import pydeck as pdk
import streamlit as st

BASE_PATH = os.getcwd()
FILE_PATH = os.path.join(BASE_PATH, "Manchester_Pub_Database.csv")

st.set_page_config(page_title="Manchester Pub Map", layout="wide")
st.title("Manchester Pub Map")

try:
    pubs = pd.read_csv(FILE_PATH)
except Exception as exc:
    st.error(f"Could not read {FILE_PATH}: {exc}")
    st.stop()

required_columns = [
    "ID", "Name", "Ranking", "Location", "Website",
    "Comments", "Lat", "Lon", "Distance from Office (km)", "Visited",
]
missing_columns = [column for column in required_columns if column not in pubs.columns]

if missing_columns:
    st.error(f"Missing required columns: {', '.join(missing_columns)}")
    st.stop()

# Convert fields used for filtering, ranking, and map positioning.
for column in ["Ranking", "Lat", "Lon", "Distance from Office (km)"]:
    pubs[column] = pd.to_numeric(pubs[column], errors="coerce")

# Interpret common CSV representations of a visited flag.
visited_values = pubs["Visited"].astype("string").str.strip().str.lower()
pubs["Visited"] = visited_values.isin({"1", "true", "yes", "y", "visited"})

# A point needs valid coordinates. Missing rankings are treated as zero.
pubs = pubs.dropna(subset=["Lat", "Lon"]).copy()
pubs["Ranking"] = pubs["Ranking"].fillna(0)

if pubs.empty:
    st.warning("No pubs with valid latitude and longitude were found.")
    st.stop()

# Set marker size and colour using the full dataset so they remain consistent
# when the user changes the filters.
start_color = [253, 224, 221]  # light pink: RGB
end_color = [209, 25, 6]       # dark red: RGB
alpha = 190

rank_min = float(pubs["Ranking"].min())
rank_max = float(pubs["Ranking"].max())

if rank_max == rank_min:
    rank_scale = pd.Series(0.5, index=pubs.index)
else:
    rank_scale = (pubs["Ranking"] - rank_min) / (rank_max - rank_min)

pubs["radius_px"] = (34 + rank_scale * 112)/50000
pubs["color"] = [
    [
        round(start + (end - start) * amount)
        for start, end in zip(start_color, end_color)
    ] + [alpha]
    for amount in rank_scale
]

# Sidebar filters.
st.sidebar.header("Filters")

visit_filter = st.sidebar.selectbox(
    "Show pubs",
    ["all pubs", "visited", "not visited"],
)

valid_distances = pubs["Distance from Office (km)"].dropna()
max_data_distance = float(valid_distances.max()) if not valid_distances.empty else 0.0
distance_input_max = max(max_data_distance, 0.1)

max_distance = st.sidebar.number_input(
    "Maximum distance (km)",
    min_value=0.0,
    max_value=distance_input_max,
    value=max_data_distance,
    step=0.1,
)

filtered_pubs = pubs.copy()

if visit_filter == "visited":
    filtered_pubs = filtered_pubs[filtered_pubs["Visited"]]
elif visit_filter == "not visited":
    filtered_pubs = filtered_pubs[~filtered_pubs["Visited"]]

# Rows without a distance are excluded when the distance filter is applied.
filtered_pubs = filtered_pubs[
    filtered_pubs["Distance from Office (km)"].notna()
    & (filtered_pubs["Distance from Office (km)"] <= max_distance)
].copy()

if not filtered_pubs.empty:
    average_ranking = (
        f"{filtered_pubs['Ranking'].mean():.2f}"
        if not filtered_pubs.empty
        else "—"
    )

    col1, col2 = st.sidebar.columns(2)
    col1.metric("Pubs on map", len(filtered_pubs))
    col2.metric("Average ranking", average_ranking)

    st.sidebar.subheader("Pub ranking")
    ranking = filtered_pubs.sort_values(
        ["Ranking", "Distance from Office (km)", "Name"],
        ascending=[False, True, True],
    )
    st.sidebar.dataframe(
        ranking[
            ["Name", "Ranking", "Visited", "Distance from Office (km)"]
        ].rename(
            columns={
                "Distance from Office (km)": "Distance (km)",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    tooltip_html = """
    <b>{Name}</b><br/>
    ID: {ID}<br/>
    Ranking: {Ranking}<br/>
    Location: {Location}<br/>
    Website: {Website}<br/>
    Comments: {Comments}<br/>
    Distance from Office: {Distance from Office (km)} km<br/>
    Visited: {Visited}<br/>
    Latitude: {Lat}<br/>
    Longitude: {Lon}
    """

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=filtered_pubs,
        get_position="[Lon, Lat]",
        get_radius="radius_px",
        radius_units="pixels",
        get_fill_color="color",
        get_line_color=[255, 255, 255, 220],
        line_width_min_pixels=1,
        stroked=True,
        filled=True,
        pickable=True,
        auto_highlight=True,
    )

    view_state = pdk.ViewState(
        latitude=float(filtered_pubs["Lat"].mean()),
        longitude=float(filtered_pubs["Lon"].mean()),
        zoom=14,
        pitch=0,
    )

    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=view_state,
        tooltip={
            "html": tooltip_html,
            "style": {
                "backgroundColor": "#222",
                "color": "white",
                "fontSize": "12px",
            },
        },
        map_style=pdk.map_styles.CARTO_LIGHT,
    )

    st.pydeck_chart(deck, use_container_width=True, height=600)
else:
    st.info("No pubs match the selected filters.")