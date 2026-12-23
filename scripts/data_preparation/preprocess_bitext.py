"""Prepare the cleaned, development and held-out Bitext datasets."""

from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]

RAW_PATH = (
    BASE_DIR / "data/raw/"
    "Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
)

OUTPUT_DIR = BASE_DIR / "data/processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 1. Load dataset
df = pd.read_csv(RAW_PATH)

print("Original shape:", df.shape)

# 2. Validate required columns
required_columns = [
    "flags",
    "instruction",
    "category",
    "intent",
    "response"
]

assert set(required_columns).issubset(df.columns)

df = df.dropna(subset=required_columns).copy()

# 3. Clean whitespace
for column in required_columns:
    df[column] = df[column].astype(str).str.strip()

df = df[
    (df["instruction"] != "") &
    (df["response"] != "")
].copy()

# 4. Normalize instructions for duplicate detection
df["instruction_key"] = (
    df["instruction"]
    .str.lower()
    .str.replace(r"\s+", " ", regex=True)
    .str.strip()
)

# 5. Identify conflicting labels
conflicts = (
    df.groupby("instruction_key")[["intent", "category"]]
    .nunique()
)

conflicting_keys = conflicts[
    (conflicts["intent"] > 1) |
    (conflicts["category"] > 1)
].index

print("Conflicting normalized instructions:",
      len(conflicting_keys))

# Exclude ambiguous records
df = df[
    ~df["instruction_key"].isin(conflicting_keys)
].copy()

# 6. Remove repeated instructions
before = len(df)

df = df.drop_duplicates(
    subset=["instruction_key"]
).copy()

print("Repeated instructions removed:",
      before - len(df))

# 7. Assign departments
department_mapping = {
    "ACCOUNT": "Account Support",
    "ORDER": "Order Management",
    "CANCEL": "Order Management",
    "REFUND": "Finance and Billing",
    "INVOICE": "Finance and Billing",
    "PAYMENT": "Finance and Billing",
    "CONTACT": "Customer Support",
    "FEEDBACK": "Customer Relations",
    "DELIVERY": "Logistics",
    "SHIPPING": "Logistics",
    "SUBSCRIPTION": "Subscription Support"
}

df["department"] = df["category"].map(
    department_mapping
)

assert df["department"].notna().all()

# 8. Add unique sample IDs
df = df.reset_index(drop=True)

df.insert(
    0,
    "sample_id",
    [f"SUP{i:05d}" for i in range(1, len(df) + 1)]
)

# 9. Stratified dataset split using pandas

test = pd.concat(
    [
        group.sample(frac=0.20, random_state=42)
        for _, group in df.groupby("intent")
    ]
)

development = df.drop(index=test.index)

# Shuffle both datasets
development = development.sample(
    frac=1, random_state=42
).reset_index(drop=True)

test = test.sample(
    frac=1, random_state=42
).reset_index(drop=True)

# 10. Validate split
assert set(development["instruction_key"]).isdisjoint(
    set(test["instruction_key"])
)

assert development["intent"].nunique() == 27
assert test["intent"].nunique() == 27

# 11. Save datasets
df.drop(columns=["instruction_key"]).to_csv(
    OUTPUT_DIR / "bitext_cleaned.csv",
    index=False
)

development.drop(columns=["instruction_key"]).to_csv(
    OUTPUT_DIR / "bitext_development.csv",
    index=False
)

test.drop(columns=["instruction_key"]).to_csv(
    OUTPUT_DIR / "bitext_test.csv",
    index=False
)

# 12. Display final results
print("\nCleaned records:", len(df))
print("Development records:", len(development))
print("Test records:", len(test))

print("\nTotal categories:", df["category"].nunique())
print("Total intents:", df["intent"].nunique())
print("Total departments:", df["department"].nunique())

print("\nDepartment distribution:")
print(df["department"].value_counts())

print("\nDevelopment intents:",
      development["intent"].nunique())

print("Test intents:", test["intent"].nunique())

print("Exact normalized instruction leakage: None")

print("\nBitext preprocessing completed successfully.")