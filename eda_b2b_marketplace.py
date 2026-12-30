# %% [markdown]
# # Exploratory Data Analysis (B2B Marketplace Data)
# Analyze CSV or JSON product and supplier listings for data quality, pricing,
# keywords, and regional patterns.
#
# Install the dependencies with:
# `pip install pandas numpy matplotlib seaborn`

# %% 1. Imports & Configuration
import re
from collections import Counter

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams["figure.figsize"] = (11, 5)
pd.set_option("display.max_columns", 50)
pd.set_option("display.max_colwidth", 80)

# %% 2. Load Data & Standardize Column Names
# Replace with your actual scraped file path (supports CSV or JSON).
DATA_PATH = "indiamart_products.csv"

if DATA_PATH.lower().endswith(".json"):
    df_raw = pd.read_json(DATA_PATH)
else:
    df_raw = pd.read_csv(DATA_PATH)

df = df_raw.copy()
df.columns = [str(column).strip().lower().replace(" ", "_") for column in df.columns]

# Map common scraper field names to a standard schema.
COLUMN_MAP = {
    "title": "product_name",
    "name": "product_name",
    "price_raw": "price",
    "cost": "price",
    "seller": "supplier_name",
    "company": "supplier_name",
    "company_name": "supplier_name",
    "location": "city",
    "supplier_city": "city",
    "query": "category",
    "search_term": "category",
}
df = df.rename(
    columns={
        source: target
        for source, target in COLUMN_MAP.items()
        if source in df.columns and target not in df.columns
    }
)

print(f"Loaded {len(df):,} rows and {df.shape[1]} columns.")
print(df.head(3))

# %% 3. Data Cleaning Helpers (Price & Location Parsing)
def parse_price(val):
    """Extract a numeric price and unit from text such as '₹ 1,25,000 / Piece'."""
    if pd.isna(val):
        return np.nan, np.nan

    text = str(val).strip()
    if any(
        phrase in text.lower()
        for phrase in ("get best price", "ask price", "call", "negotiable")
    ):
        return np.nan, "unpriced"

    number_match = re.search(r"[\d,]+(?:\.\d+)?", text)
    number = (
        float(number_match.group(0).replace(",", "")) if number_match else np.nan
    )

    unit_match = re.search(r"(?:/|\bper\b)\s*([a-zA-Z\s]+)", text, re.IGNORECASE)
    unit = unit_match.group(1).strip().lower() if unit_match else "unknown"
    return number, unit


if "price" in df.columns:
    parsed_prices = df["price"].apply(parse_price)
    df["price_num"] = parsed_prices.apply(lambda parsed: parsed[0])
    df["price_unit"] = parsed_prices.apply(lambda parsed: parsed[1])
else:
    df["price_num"] = np.nan
    df["price_unit"] = "unknown"

if "city" in df.columns:
    df["city_clean"] = df["city"].str.split(",").str[0].str.strip().str.title()

# %% 4. Data Quality Checks (Missing Values, Duplicates, Anomalies)
print("=== DATA QUALITY REPORT ===")
missing = pd.DataFrame(
    {
        "missing_count": df.isna().sum(),
        "missing_pct": (df.isna().mean() * 100).round(2),
        "dtype": df.dtypes,
        "unique_vals": df.nunique(),
    }
).sort_values("missing_pct", ascending=False)
print(missing)

dup_exact = df_raw.duplicated().sum()
subset_cols = [
    column
    for column in ("product_name", "supplier_name", "price")
    if column in df.columns
]
dup_logical = df.duplicated(subset=subset_cols).sum() if subset_cols else 0
print(f"Exact duplicate rows: {dup_exact:,}")
print(f"Logical duplicates (same {subset_cols}): {dup_logical:,}")

missing_plot = missing.loc[missing["missing_pct"] > 0, "missing_pct"]
if not missing_plot.empty:
    plt.figure(figsize=(10, 4))
    sns.barplot(x=missing_plot.values, y=missing_plot.index, color="#e07a5f")
    plt.title("Missing Data Percentage by Column")
    plt.xlabel("% Missing")
    plt.tight_layout()
    plt.show()
else:
    print("No missing values detected!")

if "price_unit" in df.columns:
    print("\nTop Price Units (shows unit inconsistencies across listings):")
    print(df["price_unit"].value_counts().head(10))

# %% 5. Summary Statistics
print("=== SUMMARY STATISTICS ===")
print(f"Total Listings: {len(df):,}")
if "supplier_name" in df.columns:
    print(f"Unique Suppliers: {df['supplier_name'].nunique():,}")
if "category" in df.columns:
    print("\nListings per Category:")
    print(df["category"].value_counts())

if df["price_num"].notna().any():
    print("\nPrice Summary (All Valid Numeric Prices):")
    print(
        df["price_num"]
        .describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95, 0.99])
        .round(2)
    )

    q1, q3 = df["price_num"].quantile([0.25, 0.75])
    iqr = q3 - q1
    upper_bound = q3 + 1.5 * iqr
    lower_bound = max(0, q1 - 1.5 * iqr)
    outliers = df[(df["price_num"] > upper_bound) | (df["price_num"] < lower_bound)]
    print(
        f"IQR Outliers detected: {len(outliers):,} "
        f"(outside [{lower_bound:,.0f}, {upper_bound:,.0f}])"
    )

# %% 6. Price Distribution Visualizations
valid_prices = df.loc[df["price_num"].notna() & (df["price_num"] > 0)].copy()

if not valid_prices.empty:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    p95 = valid_prices["price_num"].quantile(0.95)
    sns.histplot(
        valid_prices.loc[valid_prices["price_num"] <= p95, "price_num"],
        bins=30,
        kde=True,
        ax=axes[0],
        color="#3d5a80",
    )
    axes[0].set_title(f"Price Distribution (<= 95th pct: {p95:,.0f})")
    axes[0].set_xlabel("Price")

    sns.histplot(
        np.log10(valid_prices["price_num"]),
        bins=30,
        kde=True,
        ax=axes[1],
        color="#2a9d8f",
    )
    axes[1].set_title("Log10(Price) Distribution (Full Range)")
    axes[1].set_xlabel("log10(Price)")

    plt.tight_layout()
    plt.show()

    if "category" in valid_prices.columns and valid_prices["category"].nunique() > 1:
        plt.figure(figsize=(12, 5))
        sns.boxplot(data=valid_prices, x="category", y="price_num")
        plt.yscale("log")
        plt.title("Price Distribution by Category (Log Scale)")
        plt.xticks(rotation=25, ha="right")
        plt.tight_layout()
        plt.show()

# %% 7. Keyword Frequency Analysis (Product Titles)
STOPWORDS = {
    "for",
    "and",
    "with",
    "the",
    "from",
    "in",
    "of",
    "to",
    "a",
    "an",
    "on",
    "by",
    "at",
    "or",
    "is",
    "are",
    "used",
    "high",
    "quality",
    "best",
    "new",
    "type",
    "available",
    "all",
    "size",
    "industrial",
    "commercial",
    "price",
    "piece",
}

if "product_name" in df.columns:
    text = " ".join(df["product_name"].dropna().astype(str)).lower()
    tokens = re.findall(r"\b[a-z]{3,}\b", text)
    filtered_tokens = [token for token in tokens if token not in STOPWORDS]
    top_words = pd.DataFrame(
        Counter(filtered_tokens).most_common(20), columns=["keyword", "count"]
    )

    if not top_words.empty:
        plt.figure(figsize=(10, 6))
        sns.barplot(data=top_words, x="count", y="keyword", palette="viridis")
        plt.title("Top 20 Keywords in Product Titles")
        plt.xlabel("Frequency")
        plt.ylabel("")
        plt.tight_layout()
        plt.show()

# %% 8. Regional Supplier Patterns
if "city_clean" in df.columns:
    top_cities = df["city_clean"].value_counts().head(15)

    if not top_cities.empty:
        plt.figure(figsize=(11, 5.5))
        sns.barplot(x=top_cities.values, y=top_cities.index, palette="crest")
        plt.title("Top 15 Supplier Hubs by Listing Count")
        plt.xlabel("Number of Listings")
        plt.ylabel("City")
        plt.tight_layout()
        plt.show()

    if "category" in df.columns and df["category"].nunique() > 1:
        top_10_cities = df["city_clean"].value_counts().head(10).index
        city_categories = df.loc[df["city_clean"].isin(top_10_cities)]
        cross_tab = pd.crosstab(city_categories["city_clean"], city_categories["category"])
        if not cross_tab.empty:
            plt.figure(figsize=(10, 6))
            sns.heatmap(cross_tab, annot=True, fmt="d", cmap="YlGnBu")
            plt.title("Regional Specialization: Top 10 Cities vs. Categories")
            plt.tight_layout()
            plt.show()

# %% 9. Save Cleaned Dataset for Reporting
df.to_csv("cleaned_b2b_data.csv", index=False)
print("Saved cleaned dataset to cleaned_b2b_data.csv")
