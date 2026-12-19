import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import numpy as np
import folium

import geopandas as gpd
import contextily as ctx
import os

os.makedirs("output", exist_ok=True)
import matplotlib.pyplot as plt

from shapely.geometry import Point

pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', 100)

print("Libraries loaded successfully.")

# check data set

file = "Momogi_Assessment_Dataset.xlsx"

outlet = pd.read_excel(file, sheet_name="Outlet_Master")
sales = pd.read_excel(file, sheet_name="Sales_Performance")
assignment = pd.read_excel(file, sheet_name="Sales_Assignment")
dc = pd.read_excel(file, sheet_name="Distribution_Center")
competitor = pd.read_excel(file, sheet_name="Competitor_DC")

print("Data loaded successfully.")

#cek cleaning
datasets = {
    "Outlet": outlet,
    "Sales": sales,
    "Assignment": assignment,
    "Distribution Center": dc,
    "Competitor": competitor
}

for name, df in datasets.items():

    print("="*70)
    print(name)
    print("="*70)

    print(df.head())

    print("\nShape :", df.shape)

    print("\nInfo")
    print(df.info())

    print("\nMissing Value")

    print(df.isna().sum())

    print("\n")
    
#cek data cleaning2

print("Outlet Duplicate :", outlet.duplicated("outlet_id").sum())
print("Sales Duplicate :", sales.duplicated("outlet_id").sum())
print("Assignment Duplicate :", assignment.duplicated("outlet_id").sum())

#Merge data
df = (
    outlet
    .merge(sales, on="outlet_id", how="left")
    .merge(assignment, on="outlet_id", how="left")
)

print(df.shape)

df.head()

# ============================================================
# MISSING VALUE
# ============================================================

missing = pd.DataFrame({

    "Missing": df.isna().sum(),
    "Percent": round(df.isna().mean()*100,2)

})

missing.sort_values("Percent", ascending=False)

df = df.dropna(subset=["latitude","longitude"])

df["sales_l1m"] = df["sales_l1m"].fillna(0)
df["sales_l3m"] = df["sales_l3m"].fillna(0)
df["visit_l1m"] = df["visit_l1m"].fillna(0)

df["potential_score"] = df["potential_score"].fillna(
    df["potential_score"].median()
)

# ============================================================
# Coordinate validation
# ============================================================

invalid_coordinate = df[
    (df["latitude"] < -11) |
    (df["latitude"] > 6) |
    (df["longitude"] < 95) |
    (df["longitude"] > 141)
]

print(invalid_coordinate.shape)
invalid_coordinate

df = df.drop(invalid_coordinate.index)

# ============================================================
# KPI
# ============================================================

df["sales_per_visit"] = np.where(

    df["visit_l1m"]==0,

    0,

    df["sales_l1m"]/df["visit_l1m"]

)

df["sales_growth"] = np.where(

    df["sales_l3m"]==0,

    0,

    (df["sales_l1m"]*3-df["sales_l3m"])/df["sales_l3m"]

)

# ============================================================
# CREATE GEODATAFRAME
# ============================================================

gdf = gpd.GeoDataFrame(

    df,

    geometry=gpd.points_from_xy(
        df.longitude,
        df.latitude
    ),

    crs="EPSG:4326"

)

gdf.head()

dc_gdf = gpd.GeoDataFrame(

    dc,

    geometry=gpd.points_from_xy(
        dc.longitude,
        dc.latitude
    ),

    crs="EPSG:4326"

)

# ============================================================
# Competitor
# ============================================================
competitor_gdf = gpd.GeoDataFrame(

    competitor,

    geometry=gpd.points_from_xy(
        competitor.longitude,
        competitor.latitude
    ),

    crs="EPSG:4326"

)

gdf = gdf.to_crs(32748)
dc_gdf = dc_gdf.to_crs(32748)
competitor_gdf = competitor_gdf.to_crs(32748)

fig, ax = plt.subplots(figsize=(10,10))

gdf.plot(
    ax=ax,
    markersize=12,
    alpha=0.6,
    label="Outlet"
)

dc_gdf.plot(
    ax=ax,
    markersize=150,
    marker="*",
    label="Distribution Center"
)

competitor_gdf.plot(
    ax=ax,
    markersize=80,
    marker="^",
    label="Competitor"
)

plt.title("Outlet Distribution")

plt.legend()

plt.show()

summary = pd.DataFrame({

    "Total Outlet":[len(gdf)],

    "Total Sales L1M":[gdf.sales_l1m.sum()],

    "Total Sales L3M":[gdf.sales_l3m.sum()],

    "Total Visit":[gdf.visit_l1m.sum()],

    "Average Sales":[gdf.sales_l1m.mean()],

    "Average Sales per Visit":[gdf.sales_per_visit.mean()],

    "Average Potential":[gdf.potential_score.mean()]

})

summary

gdf.describe(include="all")

gdf = gdf.to_crs(epsg=3857)
dc_gdf = dc_gdf.to_crs(epsg=3857)
competitor_gdf = competitor_gdf.to_crs(epsg=3857)

fig, ax = plt.subplots(figsize=(12, 12))

# Outlet
gdf.plot(
    ax=ax,
    color="royalblue",
    markersize=18,
    alpha=0.7,
    label="Outlet"
)

# Existing DC
dc_gdf.plot(
    ax=ax,
    color="red",
    marker="*",
    markersize=250,
    label="Existing DC"
)

# Competitor DC
competitor_gdf.plot(
    ax=ax,
    color="green",
    marker="^",
    markersize=120,
    label="Competitor DC"
)

# OpenStreetMap basemap
ctx.add_basemap(
    ax,
    source=ctx.providers.CartoDB.Voyager
)

ax.set_title(
    "Momogi Outlet Distribution",
    fontsize=18,
    weight="bold"
)

ax.set_axis_off()

plt.legend()

plt.show()

# ============================================================
# DISTRIBUTION CENTER
# ============================================================

dc_point = dc_gdf.geometry.iloc[0]

print(dc_point)

# ============================================================
# DISTANCE TO DC
# ============================================================

gdf["distance_to_dc_m"] = gdf.geometry.distance(dc_point)

gdf["distance_to_dc_km"] = gdf["distance_to_dc_m"] / 1000

gdf[["outlet_name","distance_to_dc_km"]].head()

# ============================================================
# DISTANCE STATISTICS
# ============================================================

gdf["distance_to_dc_km"].describe()

# ============================================================
# SALESMAN KPI
# ============================================================

salesman_summary = (

    gdf

    .groupby("salesman")

    .agg(

        Total_Outlet=("outlet_id","count"),

        Total_Sales=("sales_l1m","sum"),

        Average_Sales=("sales_l1m","mean"),

        Total_Visit=("visit_l1m","sum"),

        Average_Potential=("potential_score","mean"),

        Average_Distance=("distance_to_dc_km","mean")

    )

    .reset_index()

)

salesman_summary

salesman_summary["Sales_per_Visit"] = (

    salesman_summary["Total_Sales"]

    /

    salesman_summary["Total_Visit"]

)

salesman_summary


# ============================================================
# NORMALIZATION
# ============================================================

salesman_summary["Outlet_Score"] = (

    salesman_summary["Total_Outlet"]

    /

    salesman_summary["Total_Outlet"].max()

)

salesman_summary["Sales_Score"] = (

    salesman_summary["Total_Sales"]

    /

    salesman_summary["Total_Sales"].max()

)

salesman_summary["Distance_Score"] = (

    salesman_summary["Average_Distance"]

    /

    salesman_summary["Average_Distance"].max()

)

salesman_summary["Workload_Index"] = (

    salesman_summary["Outlet_Score"]*0.4

    +

    salesman_summary["Sales_Score"]*0.4

    +

    salesman_summary["Distance_Score"]*0.2

)

salesman_summary

# ============================================================
# Territory salesman
# ============================================================

fig, ax = plt.subplots(figsize=(12,12))

gdf.plot(

    ax=ax,

    column="salesman",

    categorical=True,

    legend=True,

    markersize=25,

    alpha=0.8

)

dc_gdf.plot(

    ax=ax,

    color="red",

    marker="*",

    markersize=250,

    label="Distribution Center"

)

import contextily as ctx

ctx.add_basemap(

    ax,

    source=ctx.providers.CartoDB.Positron

)

ax.set_axis_off()

plt.title("Existing Sales Territory")

plt.show()

# ============================================================
# Territory area salesman
# ============================================================
territory = (

    gdf

    .dissolve(by="salesman")

)

territory["geometry"] = territory.convex_hull

territory

fig, ax = plt.subplots(figsize=(12,12))

territory.boundary.plot(

    ax=ax,

    linewidth=3,

    color="black"

)

gdf.plot(

    ax=ax,

    column="salesman",

    categorical=True,

    legend=True,

    markersize=20

)

ctx.add_basemap(

    ax,

    source=ctx.providers.CartoDB.Positron

)

ax.set_axis_off()

plt.show()

# ============================================================
# Top 10
# ============================================================

top10 = (

    gdf

    .sort_values(

        "sales_l1m",

        ascending=False

    )

    .head(10)

)

top10[

    [

        "outlet_name",

        "salesman",

        "sales_l1m",

        "visit_l1m"

    ]

]

# ============================================================
# sales distribution
# ============================================================
plt.figure(figsize=(8,5))

gdf.boxplot(

    column="sales_l1m",

    by="salesman",

    grid=False

)

plt.suptitle("")

plt.title("Sales Distribution by Salesman")

plt.ylabel("Sales")

plt.show()

salesman_summary.sort_values(

    "Workload_Index",

    ascending=False

)

salesman_summary.to_csv(

    "output/salesman_summary.csv",

    index=False

)

gdf.to_file(

    "output/outlet_existing.geojson",

    driver="GeoJSON"

)

territory.to_file(

    "output/existing_territory.geojson",

    driver="GeoJSON"

)

# ============================================================
# Part 3
# KMEANS
# ============================================================

from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

features = gdf.copy()

X = features[["geometry"]].copy()

X["x"] = features.geometry.x
X["y"] = features.geometry.y

X = X[["x", "y"]]

X.head()

scaler = StandardScaler()

X_scaled = scaler.fit_transform(X)

kmeans = KMeans(
    n_clusters=5,
    random_state=42,
    n_init=20
)

gdf["cluster"] = kmeans.fit_predict(X_scaled)

gdf.head()

fig, ax = plt.subplots(figsize=(12,12))

gdf.plot(
    ax=ax,
    column="cluster",
    categorical=True,
    cmap="tab10",
    legend=True,
    markersize=20,
    alpha=0.8
)

dc_gdf.plot(
    ax=ax,
    color="red",
    marker="*",
    markersize=250
)

ctx.add_basemap(
    ax,
    source=ctx.providers.CartoDB.Positron
)

ax.set_axis_off()

plt.title("Optimized Territory (KMeans)")

plt.show()

cluster_boundary = gdf.dissolve(by="cluster")

cluster_boundary["geometry"] = cluster_boundary.convex_hull

fig, ax = plt.subplots(figsize=(12,12))

cluster_boundary.boundary.plot(
    ax=ax,
    linewidth=3,
    color="black"
)

gdf.plot(
    ax=ax,
    column="cluster",
    categorical=True,
    cmap="tab10",
    markersize=20,
    alpha=0.8
)

ctx.add_basemap(
    ax,
    source=ctx.providers.CartoDB.Positron
)

ax.set_axis_off()

plt.title("Optimized Territory Boundary")

plt.show()

cluster_summary = (

    gdf

    .groupby("cluster")

    .agg(

        Total_Outlet=("outlet_id","count"),

        Total_Sales=("sales_l1m","sum"),

        Average_Sales=("sales_l1m","mean"),

        Total_Visit=("visit_l1m","sum"),

        Avg_Potential=("potential_score","mean"),

        Avg_Distance=("distance_to_dc_km","mean")

    )

    .reset_index()

)

cluster_summary

#Compare before vs after cluster

salesman_summary
cluster_summary

comparison = pd.DataFrame({

    "Existing Outlet":salesman_summary.Total_Outlet.values,

    "Optimized Outlet":cluster_summary.Total_Outlet.values,

    "Existing Sales":salesman_summary.Total_Sales.values,

    "Optimized Sales":cluster_summary.Total_Sales.values

})

comparison

def cv(series):
    return series.std() / series.mean()

print("Current Outlet CV :", cv(salesman_summary.Total_Outlet))
print("Optimized Outlet CV :", cv(cluster_summary.Total_Outlet))

print("Current Sales CV :", cv(salesman_summary.Total_Sales))
print("Optimized Sales CV :", cv(cluster_summary.Total_Sales))

centers = scaler.inverse_transform(kmeans.cluster_centers_)

centers_df = pd.DataFrame(
    centers,
    columns=["x", "y"]
)

centers_gdf = gpd.GeoDataFrame(
    centers_df,
    geometry=gpd.points_from_xy(
        centers_df.x,
        centers_df.y
    ),
    crs=gdf.crs
)

fig, ax = plt.subplots(figsize=(13,13))

cluster_boundary.boundary.plot(
    ax=ax,
    linewidth=2,
    color="black"
)

gdf.plot(
    ax=ax,
    column="cluster",
    categorical=True,
    cmap="tab10",
    markersize=20,
    alpha=0.8
)

centers_gdf.plot(
    ax=ax,
    marker="X",
    color="yellow",
    markersize=220,
    edgecolor="black",
    label="Cluster Center"
)

dc_gdf.plot(
    ax=ax,
    marker="*",
    color="red",
    markersize=300,
    label="Existing DC"
)

ctx.add_basemap(
    ax,
    source=ctx.providers.CartoDB.Positron
)

plt.legend()

ax.set_axis_off()

plt.title("Recommended Sales Territories")

plt.show()

gdf.to_csv(
    "output/tables/outlet_cluster.csv",
    index=False
)

cluster_summary.to_csv(
    "output/tables/cluster_summary.csv",
    index=False
)

cluster_boundary.to_file(
    "output/geojson/cluster_boundary.geojson",
    driver="GeoJSON"
)

# ============================================================
# Should we open new distribution center ?
# ============================================================

# ============================================================
# TERRITORY KPI
# ============================================================

territory_kpi = (

    gdf

    .groupby("cluster")

    .agg(

        Outlet=("outlet_id","count"),

        Sales=("sales_l1m","sum"),

        Visit=("visit_l1m","sum"),

        Avg_Distance=("distance_to_dc_km","mean"),

        Avg_Potential=("potential_score","mean")

    )

    .reset_index()

)

territory_kpi

# ============================================================
# NORMALIZATION
# ============================================================

from sklearn.preprocessing import MinMaxScaler

scaler = MinMaxScaler()

cols = [
    "Outlet",
    "Sales",
    "Avg_Distance",
    "Avg_Potential"
]

territory_kpi[cols] = scaler.fit_transform(
    territory_kpi[cols]
)

territory_kpi

# ============================================================
# LOCATION SCORE
# ============================================================

territory_kpi["Location_Score"] = (

    territory_kpi["Sales"]*0.35

    +

    territory_kpi["Outlet"]*0.30

    +

    territory_kpi["Avg_Distance"]*0.25

    +

    territory_kpi["Avg_Potential"]*0.10

)

territory_kpi.sort_values(
    "Location_Score",
    ascending=False
)
best_cluster = territory_kpi.sort_values(

    "Location_Score",

    ascending=False

).iloc[0]["cluster"]

print(best_cluster)

candidate = gdf[

    gdf.cluster == best_cluster

].copy()

candidate.head()

# ============================================================
# WEIGHTED CENTER
# ============================================================

x = candidate.geometry.x

y = candidate.geometry.y

w = candidate.sales_l1m

center_x = np.average(
    x,
    weights=w
)

center_y = np.average(
    y,
    weights=w
)

candidate_dc = gpd.GeoDataFrame(

    pd.DataFrame({

        "cluster":[best_cluster],

        "score":[territory_kpi.Location_Score.max()]

    }),

    geometry=[Point(center_x,center_y)],

    crs=gdf.crs

)

candidate_dc

candidate["distance_new_dc"] = (

    candidate.geometry.distance(

        candidate_dc.geometry.iloc[0]

    )

)/1000

candidate["distance_existing_dc"] = (

    candidate.distance_to_dc_km

)

candidate.head()

comparison = pd.DataFrame({

    "Existing DC Distance":[

        candidate.distance_existing_dc.mean()

    ],

    "New DC Distance":[

        candidate.distance_new_dc.mean()

    ]

})

comparison

fig, ax = plt.subplots(figsize=(13,13))

cluster_boundary.boundary.plot(
    ax=ax,
    color="gray",
    linewidth=2
)

gdf.plot(
    ax=ax,
    column="cluster",
    cmap="tab10",
    markersize=18,
    alpha=0.6
)

dc_gdf.plot(
    ax=ax,
    marker="*",
    color="red",
    markersize=300,
    label="Existing DC"
)

candidate_dc.plot(
    ax=ax,
    marker="P",
    color="gold",
    edgecolor="black",
    markersize=260,
    label="Recommended DC"
)

ctx.add_basemap(
    ax,
    source=ctx.providers.CartoDB.Positron
)

plt.legend()

ax.set_axis_off()

plt.title("Recommended Distribution Point")
plt.show()

saved = (

    candidate.distance_existing_dc.mean()

    -

    candidate.distance_new_dc.mean()

)

print(f"Average distance reduced: {saved:.2f} km")

candidate.to_csv(

    "output/tables/candidate_cluster.csv",

    index=False

)

candidate_dc.to_file(

    "output/geojson/recommended_dc.geojson",

    driver="GeoJSON"

)

territory_kpi.to_csv(

    "output/tables/territory_score.csv",

    index=False

)

# ============================================================
# EXECUTIVE KPI
# ============================================================

executive = pd.DataFrame({

    "Metric":[

        "Total Outlet",

        "Total Sales",

        "Total Visit",

        "Existing Salesman",

        "Proposed Territory",

        "Existing DC",

        "Recommended DC"

    ],

    "Value":[

        len(gdf),

        round(gdf.sales_l1m.sum(),0),

        round(gdf.visit_l1m.sum(),0),

        gdf.salesman.nunique(),

        gdf.cluster.nunique(),

        len(dc_gdf),

        len(candidate_dc)

    ]

})

executive

# ============================================================
# BEFORE VS AFTER
# ============================================================

comparison = pd.DataFrame({

    "Current Outlet":

        salesman_summary["Total_Outlet"],

    "Optimized Outlet":

        cluster_summary["Total_Outlet"],

    "Current Sales":

        salesman_summary["Total_Sales"],

    "Optimized Sales":

        cluster_summary["Total_Sales"]

})

comparison

plt.figure(figsize=(8,5))

comparison[["Current Outlet","Optimized Outlet"]].plot(

    kind="bar"

)

plt.title("Outlet Distribution")

plt.ylabel("Number of Outlet")

plt.show()

plt.figure(figsize=(8,5))

comparison[["Current Sales","Optimized Sales"]].plot(

    kind="bar"

)

plt.title("Sales Distribution")

plt.ylabel("Sales")

plt.show()

territory_summary = (

    gdf

    .groupby("cluster")

    .agg(

        Outlet=("outlet_id","count"),

        Sales=("sales_l1m","sum"),

        Visit=("visit_l1m","sum"),

        Potential=("potential_score","mean")

    )

    .reset_index()

)

territory_summary

fig.savefig(

    "output/maps/existing_territory.png",

    dpi=300,

    bbox_inches="tight"

)

fig.savefig(

    "output/maps/optimized_territory.png",

    dpi=300,

    bbox_inches="tight"

)

fig.savefig(

    "output/maps/recommended_dc.png",

    dpi=300,

    bbox_inches="tight"

)


powerbi = gdf.copy()

powerbi["longitude"] = powerbi.to_crs(4326).geometry.x

powerbi["latitude"] = powerbi.to_crs(4326).geometry.y

powerbi.drop(

    columns="geometry",

    inplace=True

)

powerbi.to_csv(

    "output/tables/powerbi_dataset.csv",

    index=False

)

