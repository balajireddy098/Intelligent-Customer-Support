"""Dataset inspection and integrity summary."""

from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = (
    BASE_DIR / "data/raw/"
    "Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
)

df = pd.read_csv(DATA_PATH)

print("\nDataset Shape:")
print(df.shape)

print("\nColumn Names:")
print(df.columns.tolist())

print("\nMissing Values:")
print(df.isnull().sum())

print("\nDuplicate Records:")
print(df.duplicated().sum())

print("\nRepeated Instructions:")
print(df["instruction"].duplicated().sum())

print("\nTotal Categories:", df["category"].nunique())
print("Total Intents:", df["intent"].nunique())

print("\nCategory Distribution:")
print(df["category"].value_counts())

print("\nIntent Distribution:")
print(df["intent"].value_counts())

# Check whether an instruction has conflicting intent labels
conflicts = df.groupby("instruction")["intent"].nunique()

print("\nInstructions with conflicting intents:")
print((conflicts > 1).sum())

# Inspect one sample from each category
print("\nSample Records:")

for category in df["category"].unique():

    row = df[df["category"] == category].sample(
        n=1,
        random_state=42
    ).iloc[0]

    print("\n" + "=" * 60)
    print("Category:", row["category"])
    print("Intent:", row["intent"])
    print("Instruction:", row["instruction"])
    print("Response:", row["response"])

print("\nDataset inspection completed.")