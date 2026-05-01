import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# ---------------------------
# GLOBAL STYLE
# ---------------------------
plt.rcParams["figure.facecolor"] = "white"
plt.rcParams["axes.facecolor"] = "white"
plt.rcParams["axes.edgecolor"] = "black"
plt.rcParams["axes.linewidth"] = 1.2
plt.rcParams["xtick.color"] = "black"
plt.rcParams["ytick.color"] = "black"
plt.rcParams["text.color"] = "black"
plt.rcParams["axes.labelcolor"] = "black"
plt.rcParams["legend.edgecolor"] = "black"

# Load data
metrics = pd.read_json("outputs/ablation/metrics.json")
latency = pd.read_csv("outputs/ablation/latency.csv")

# ---------------------------
# HELPER FUNCTION
# ---------------------------
def style_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("black")
    ax.spines["bottom"].set_color("black")
    ax.spines["left"].set_linewidth(1.2)
    ax.spines["bottom"].set_linewidth(1.2)
    ax.grid(False)

# ---------------------------
# 1. EXACT MATCH ACCURACY
# ---------------------------
fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(
    metrics["mode"],
    metrics["exact_match_accuracy"],
    color="white",
    edgecolor="black",
    linewidth=1.5
)
ax.set_title("Exact Match Accuracy Comparison")
ax.set_xlabel("Model")
ax.set_ylabel("Accuracy")
ax.tick_params(axis="x", rotation=45)
style_axes(ax)
plt.tight_layout()
plt.savefig("outputs/ablation/accuracy_comparison.png", dpi=300, bbox_inches="tight")
plt.show()

# ---------------------------
# 2. MACRO F1 (OUTLINE GROUPED BAR GRAPH)
# ---------------------------
x = np.arange(len(metrics["mode"]))
width = 0.18

fig, ax = plt.subplots(figsize=(10, 5))

ax.bar(
    x - 1.5 * width,
    metrics["macro_f1_streams"],
    width,
    label="Streams",
    color="white",
    edgecolor="black",
    linewidth=1.5
)

ax.bar(
    x - 0.5 * width,
    metrics["macro_f1_careers"],
    width,
    label="Careers",
    color="white",
    edgecolor="black",
    linewidth=1.5
)

ax.bar(
    x + 0.5 * width,
    metrics["macro_f1_exams"],
    width,
    label="Exams",
    color="white",
    edgecolor="black",
    linewidth=1.5
)

ax.bar(
    x + 1.5 * width,
    metrics["macro_f1_gov_jobs"],
    width,
    label="Gov Jobs",
    color="white",
    edgecolor="black",
    linewidth=1.5
)

ax.set_xticks(x)
ax.set_xticklabels(metrics["mode"], rotation=45)
ax.set_title("Macro F1 Score Comparison")
ax.set_xlabel("Model")
ax.set_ylabel("F1 Score")
ax.legend(frameon=True, facecolor="white")
style_axes(ax)
plt.tight_layout()
plt.savefig("outputs/ablation/f1_comparison.png", dpi=300, bbox_inches="tight")
plt.show()

# ---------------------------
# 3. LATENCY COMPARISON
# ---------------------------
latency_avg = latency.groupby("mode")["latency_ms"].mean().reset_index()

fig, ax = plt.subplots(figsize=(8, 5))
ax.bar(
    latency_avg["mode"],
    latency_avg["latency_ms"],
    color="white",
    edgecolor="black",
    linewidth=1.5
)
ax.set_title("Latency Comparison")
ax.set_xlabel("Model")
ax.set_ylabel("Average Latency (ms)")
ax.tick_params(axis="x", rotation=45)
style_axes(ax)
plt.tight_layout()
plt.savefig("outputs/ablation/latency_comparison.png", dpi=300, bbox_inches="tight")
plt.show()

# ---------------------------
# 4. RETRIEVAL QUALITY GRAPH
# ---------------------------
# Replace these placeholder values later with real retrieval metrics
retrieval_data = pd.DataFrame({
    "mode": metrics["mode"],
    "precision_at_3": [0.42, 0.55, 0.50, 0.68, 0.70, 0.82],
    "hit_at_5": [0.60, 0.75, 0.70, 0.85, 0.88, 0.93]
})

x = np.arange(len(retrieval_data["mode"]))
width = 0.3

fig, ax = plt.subplots(figsize=(9, 5))

ax.bar(
    x - width / 2,
    retrieval_data["precision_at_3"],
    width,
    label="Precision@3",
    color="white",
    edgecolor="black",
    linewidth=1.5
)

ax.bar(
    x + width / 2,
    retrieval_data["hit_at_5"],
    width,
    label="Hit@5",
    color="white",
    edgecolor="black",
    linewidth=1.5
)

ax.set_xticks(x)
ax.set_xticklabels(retrieval_data["mode"], rotation=45)
ax.set_title("Retrieval Quality Comparison")
ax.set_xlabel("Model")
ax.set_ylabel("Score")
ax.legend(frameon=True, facecolor="white")
style_axes(ax)
plt.tight_layout()
plt.savefig("outputs/ablation/retrieval_quality.png", dpi=300, bbox_inches="tight")
plt.show()

# ---------------------------
# 5. TOP-K PERFORMANCE CURVE
# ---------------------------
# Replace these placeholder values later with real top-k results
topk_data = {
    "mode": metrics["mode"].tolist(),
    "Top-1": [0.47, 0.28, 0.37, 0.58, 0.52, 0.81],
    "Top-3": [0.65, 0.50, 0.55, 0.72, 0.70, 0.88],
    "Top-5": [0.75, 0.65, 0.68, 0.82, 0.80, 0.93]
}

fig, ax = plt.subplots(figsize=(9, 5))

line_styles = ["-", "--", "-.", ":", "-", "--"]

for i, mode in enumerate(topk_data["mode"]):
    ax.plot(
        ["Top-1", "Top-3", "Top-5"],
        [topk_data["Top-1"][i], topk_data["Top-3"][i], topk_data["Top-5"][i]],
        linestyle=line_styles[i % len(line_styles)],
        marker="o",
        color="black",
        linewidth=1.5,
        markersize=5,
        label=mode
    )

ax.set_title("Top-K Performance Curve")
ax.set_xlabel("K")
ax.set_ylabel("Accuracy")
ax.legend(frameon=True, facecolor="white")
style_axes(ax)
plt.tight_layout()
plt.savefig("outputs/ablation/topk_curve.png", dpi=300, bbox_inches="tight")
plt.show()