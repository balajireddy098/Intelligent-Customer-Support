
import sys
import json
import time
import argparse
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE_DIR / "src"))

from classifier import classify_ticket


TEST_PATH = (
    BASE_DIR / "data" / "processed" / "bitext_test.csv"
)

OUTPUT_DIR = BASE_DIR / "outputs"

OUTPUT_DIR.mkdir(exist_ok=True)

SAMPLE_PATH = OUTPUT_DIR / "evaluation_sample.csv"
RESULT_PATH = OUTPUT_DIR / "classification_predictions.csv"
METRICS_PATH = OUTPUT_DIR / "classification_metrics.json"
INTENT_PATH = OUTPUT_DIR / "intent_performance.csv"
CONFUSION_PATH = OUTPUT_DIR / "intent_confusion_matrix.csv"
FRESH_SAMPLE_PATH = OUTPUT_DIR / "fresh_evaluation_sample.csv"
FRESH_RESULT_PATH = OUTPUT_DIR / "fresh_classification_predictions.csv"
FRESH_METRICS_PATH = OUTPUT_DIR / "fresh_classification_metrics.json"
FRESH_INTENT_PATH = OUTPUT_DIR / "fresh_intent_performance.csv"
FRESH_CONFUSION_PATH = OUTPUT_DIR / "fresh_intent_confusion_matrix.csv"

SAMPLES_PER_INTENT = 3
RANDOM_SEED = 42


def calculate_metrics(frame, actual_col, predicted_col):

    labels = sorted(
        set(frame[actual_col])
        | set(frame[predicted_col])
    )

    precision_values = []
    recall_values = []
    f1_values = []

    for label in labels:

        actual = frame[actual_col] == label
        predicted = frame[predicted_col] == label

        tp = int((actual & predicted).sum())
        fp = int((~actual & predicted).sum())
        fn = int((actual & ~predicted).sum())

        precision = tp / (tp + fp) if tp + fp else 0

        recall = tp / (tp + fn) if tp + fn else 0

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0
        )

        precision_values.append(precision)
        recall_values.append(recall)
        f1_values.append(f1)

    accuracy = (
        frame[actual_col] == frame[predicted_col]
    ).mean()

    return {
        "accuracy": round(float(accuracy), 4),
        "macro_precision": round(
            sum(precision_values) / len(labels), 4
        ),
        "macro_recall": round(
            sum(recall_values) / len(labels), 4
        ),
        "macro_f1": round(
            sum(f1_values) / len(labels), 4
        )
    }


def main(fresh=False):

    dataset = pd.read_csv(TEST_PATH)

    if fresh:
        excluded_ids = set()
        if SAMPLE_PATH.exists():
            excluded_ids.update(pd.read_csv(SAMPLE_PATH)["sample_id"])
        if RESULT_PATH.exists():
            excluded_ids.update(pd.read_csv(RESULT_PATH)["sample_id"])

        available = dataset[
            ~dataset["sample_id"].isin(excluded_ids)
        ]
        sample = (
            available.groupby("intent", group_keys=False)
            .sample(
                n=SAMPLES_PER_INTENT,
                random_state=RANDOM_SEED + 1
            )
            .sample(
                frac=1,
                random_state=RANDOM_SEED + 1
            )
            .reset_index(drop=True)
        )
        sample_path = FRESH_SAMPLE_PATH
        result_path = FRESH_RESULT_PATH
        metrics_path = FRESH_METRICS_PATH
        intent_path = FRESH_INTENT_PATH
        confusion_path = FRESH_CONFUSION_PATH
    else:
        sample = (
            dataset.groupby("intent", group_keys=False)
            .sample(
                n=SAMPLES_PER_INTENT,
                random_state=RANDOM_SEED
            )
            .sample(
                frac=1,
                random_state=RANDOM_SEED
            )
            .reset_index(drop=True)
        )
        sample_path = SAMPLE_PATH
        result_path = RESULT_PATH
        metrics_path = METRICS_PATH
        intent_path = INTENT_PATH
        confusion_path = CONFUSION_PATH

    sample.to_csv(sample_path, index=False)


    assert sample["intent"].nunique() == 27
    assert len(sample) == 81

    completed_ids = set()

    if result_path.exists():

        previous = pd.read_csv(result_path)

        if previous["sample_id"].duplicated().any():
            raise ValueError("Duplicate evaluation results")

        if not set(previous["sample_id"]).issubset(
            set(sample["sample_id"])
        ):
            raise ValueError(
                "Existing results do not match evaluation sample"
            )

        completed_ids = set(previous["sample_id"])

    print("=" * 60)
    print("KAGGLE DATASET CLASSIFICATION EVALUATION")
    print("=" * 60)

    print("Held-out records:", len(dataset))
    print("Evaluation sample:", len(sample))
    print("Intents:", sample["intent"].nunique())
    print("Categories:", sample["category"].nunique())
    print("Previously completed:", len(completed_ids))

    start = time.perf_counter()

    completed = len(completed_ids)

    for _, row in sample.iterrows():

        if row["sample_id"] in completed_ids:
            continue

        request_start = time.perf_counter()

        error = ""

        try:

            prediction = classify_ticket(
                row["instruction"]
            )

            predicted_intent = prediction.intent
            predicted_category = prediction.category
            predicted_department = prediction.department
            predicted_priority = prediction.priority
            predicted_sentiment = prediction.sentiment

        except Exception as exc:

            predicted_intent = "ERROR"
            predicted_category = "ERROR"
            predicted_department = "ERROR"
            predicted_priority = "ERROR"
            predicted_sentiment = "ERROR"

            error = type(exc).__name__

        latency = time.perf_counter() - request_start

        correct = predicted_intent == row["intent"]

        record = {
            "sample_id": row["sample_id"],
            "instruction": row["instruction"],
            "actual_intent": row["intent"],
            "predicted_intent": predicted_intent,
            "actual_category": row["category"],
            "predicted_category": predicted_category,
            "actual_department": row["department"],
            "predicted_department": predicted_department,
            "predicted_priority": predicted_priority,
            "predicted_sentiment": predicted_sentiment,
            "intent_correct": correct,
            "latency_seconds": round(latency, 2),
            "error": error
        }

        pd.DataFrame([record]).to_csv(
            result_path,
            mode="a",
            header=not result_path.exists(),
            index=False
        )

        completed += 1

        print(
            f"[{completed}/{len(sample)}] "
            f"{row['intent']} -> {predicted_intent} | "
            f"{'PASS' if correct else 'FAIL'} | "
            f"{latency:.2f}s",
            flush=True
        )

    results = pd.read_csv(result_path)

    assert len(results) == len(sample)

    metrics = {
        "dataset": "Bitext Customer Support",
        "model": "qwen3:4b",
        "random_seed": RANDOM_SEED,
        "held_out_dataset_size": len(dataset),
        "evaluated_samples": len(results),
        "intent_count": sample["intent"].nunique(),
        "category_count": sample["category"].nunique(),
        "correct_intent_predictions": int(
            (
                results["actual_intent"]
                == results["predicted_intent"]
            ).sum()
        ),
        "intent_metrics": calculate_metrics(
            results,
            "actual_intent",
            "predicted_intent"
        ),
        "category_metrics": calculate_metrics(
            results,
            "actual_category",
            "predicted_category"
        ),
        "department_metrics": calculate_metrics(
            results,
            "actual_department",
            "predicted_department"
        ),
        "average_latency_seconds": round(
            float(results["latency_seconds"].mean()), 2
        ),
        "median_latency_seconds": round(
            float(results["latency_seconds"].median()), 2
        ),
        "p95_latency_seconds": round(
            float(results["latency_seconds"].quantile(0.95)), 2
        ),
        "total_inference_seconds": round(
            float(results["latency_seconds"].sum()), 2
        ),
        "execution_errors": int(
            (results["predicted_intent"] == "ERROR").sum()
        ),
        "unknown_predictions": int(
            (results["predicted_intent"] == "unknown").sum()
        )
    }

    with open(metrics_path, "w", encoding="utf-8") as file:

        json.dump(metrics, file, indent=4)

    results["correct"] = (
        results["actual_intent"]
        == results["predicted_intent"]
    )

    intent_performance = (
        results.groupby("actual_intent")
        .agg(
            total=("correct", "count"),
            correct=("correct", "sum"),
            accuracy=("correct", "mean"),
            average_latency=("latency_seconds", "mean")
        )
        .reset_index()
    )

    intent_performance["accuracy"] = (
        intent_performance["accuracy"].round(4)
    )

    intent_performance.to_csv(
        intent_path,
        index=False
    )

    confusion = pd.crosstab(
        results["actual_intent"],
        results["predicted_intent"],
        rownames=["Actual"],
        colnames=["Predicted"]
    )

    confusion.to_csv(confusion_path)

    print("\n" + "=" * 60)
    print("FINAL EVALUATION RESULTS")
    print("=" * 60)

    print(json.dumps(metrics, indent=4))

    print("\nEvidence files saved:")

    for path in [
        sample_path,
        result_path,
        metrics_path,
        intent_path,
        confusion_path
    ]:
        print(path.name)

    print(
        "\nCurrent run duration:",
        round(time.perf_counter() - start, 2),
        "seconds"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Evaluate a reproducible sample excluding original evaluated IDs",
    )
    args = parser.parse_args()
    main(fresh=args.fresh)
