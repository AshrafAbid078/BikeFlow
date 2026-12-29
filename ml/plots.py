"""Static diagnostics from saved split-specific predictions and summaries."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.models import MODEL_ORDER
from ml.splits import PARTITIONS
from ml.data import hourly_index

MODEL_LABELS = ("Previous hour", "Previous day", "Previous week", "Ridge", "Random Forest", "XGBoost")
INK = "#1f2937"
TEAL = "#0f766e"
SLATE = "#64748b"
AMBER = "#b45309"


def save_plots(root: Path, predictions: pd.DataFrame, metrics: dict, importance: dict) -> list[str]:
    root.mkdir(parents=True, exist_ok=True)
    model = metrics["champion"]
    names = dict(zip(MODEL_ORDER, MODEL_LABELS, strict=True))
    test = predictions.loc[(predictions["split"] == "test") & (predictions["model"] == model)].copy()
    labels = pd.DatetimeIndex(pd.to_datetime(test.pop("target_timestamp")), name="timestamp")
    test.index = labels
    files = []

    def save(fig, name):
        path = root / name
        fig.savefig(path, dpi=130, facecolor="white", bbox_inches="tight")
        plt.close(fig)
        files.append(name)

    timeline = test.reindex(hourly_index(*PARTITIONS["test"]))
    fig, ax = plt.subplots(figsize=(11, 3.8), layout="constrained")
    ax.plot(timeline.index, timeline["actual"], color=SLATE, alpha=0.8, lw=1, label="Actual")
    ax.plot(timeline.index, timeline["prediction"], color=TEAL, lw=1, label="Forecast")
    ax.set(
        title=f"{names[model]} on the December 2012 holdout",
        ylabel="Rentals per hour", xlabel="Dataset-local date",
    )
    locator = mdates.AutoDateLocator()
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
    ax.legend(frameon=False, ncol=2)
    save(fig, "holdout-timeline.png")

    fig, (hist, hour) = plt.subplots(1, 2, figsize=(11, 3.8), layout="constrained")
    hist.hist(test["residual"], bins=29, color=TEAL)
    hist.axvline(0, color=INK, lw=1)
    hist.set(title="December residuals", xlabel="Actual minus forecast (rentals/hour)", ylabel="Scored hours")
    hourly = [b for b in metrics["segments"]["test"][model] if b["group"] == "hour"]
    hour.bar([int(b["bin"]) for b in hourly], [b["mae"] if b["mae"] is not None else np.nan for b in hourly],
             color=AMBER)
    hour.set(title="December MAE by hour", xlabel="Dataset-local hour", ylabel="MAE (rentals/hour)")
    hour.set_xticks(range(0, 24, 3))
    save(fig, "holdout-errors.png")

    score = {(r["split"], r["model"]): r["mae"] for r in metrics["benchmarks"]}
    positions = np.arange(len(MODEL_ORDER))
    fig, ax = plt.subplots(figsize=(9, 4.2), layout="constrained")
    for split, offset, color, label in [
        ("validation", -0.18, SLATE, "October–November validation"),
        ("test", 0.18, TEAL, "December test"),
    ]:
        ax.bar(positions + offset, [score[split, n] for n in MODEL_ORDER], width=0.36, color=color, label=label)
    ax.set_xticks(positions, MODEL_LABELS, rotation=20, ha="right")
    ax.set(title="Mean absolute error by experiment", ylabel="MAE (rentals/hour)")
    ax.legend(frameon=False)
    save(fig, "split-comparison.png")

    shown = list(reversed(importance["importance"][:12]))
    fig, ax = plt.subplots(figsize=(8, 4.8), layout="constrained")
    ax.barh([row["feature"] for row in shown], [row["mean_abs_contribution"] for row in shown], color=TEAL)
    ax.set(
        title=f"{names[model]} global importance on eligible validation hours",
        xlabel="Mean absolute contribution (rentals/hour)",
    )
    save(fig, "global-importance.png")
    return files
