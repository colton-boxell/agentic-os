#!/opt/hermes/.venv/bin/python3
"""
Figure 1 — The Jagged AI Frontier and Quadrant Positioning
AI + Society Series, Paper 2: AI and the Workforce

DATA BASIS AND HONESTY CONSTRAINTS
====================================
Source: Dell'Acqua et al. (2023), "Navigating the Jagged Technological
Frontier," Harvard Business School Working Paper 24-013.

What Dell'Acqua et al. actually measured:
  - Field experiment with BCG consultants on 18 distinct tasks
  - Outcome: whether GPT-4 assistance RAISED or LOWERED worker performance
  - Inside frontier (AI helped): aggregate performance gain of ~+40%
  - Outside frontier (AI hurt): aggregate performance loss of ~-19%
  - Individual per-task performance scores are NOT published in the paper.

What this figure honestly represents:
  - Y positions: the TWO aggregate cluster values (+0.40, -0.19) only.
    Tasks are plotted at their cluster mean. No per-task Y variation is shown
    because per-task scores are not available from the published paper.
  - X positions: task category placement, ordered to make the jagged pattern
    visible. Order is our editorial arrangement, not a Dell'Acqua axis.
  - Frontier polyline: ILLUSTRATIVE. Shows the concept of an irregular
    boundary; it is not a regression line or empirically fitted curve.
  - "Naïve smooth frontier": our editorial addition — shows what a simple
    cognitive-difficulty model would predict, to contrast with actual finding.
  - Adjacency band: STRUCTURAL INTERPRETATION by this paper.
    Dell'Acqua et al. do not define an adjacency band. We define it as the
    zone approaching the frontier from below (Y in [-0.15, 0.0]).
    This is a modeling assumption, declared explicitly in the caption.
  - Logistics coordination and HVAC: INFERRED from task-layer structural
    analysis. These sectors are not in Dell'Acqua et al.'s sample.

APA 7.0 caption (insert in paper):
  Figure 1. The jagged AI frontier and quadrant positioning.
  Inside/outside frontier classification derived from Dell'Acqua et al. (2023).
  Task points are plotted at aggregate cluster values (inside: +40%; outside:
  -19%); per-task performance scores are not published. Frontier polyline is
  illustrative. The adjacency band (shaded) is a structural interpretation by
  the authors: tasks approaching Y = 0 from below, where implementation design
  determines whether frontier advance produces Q3 harm or Q4 leverage.
  Logistics and HVAC positions are structural inferences from task-layer
  analysis; these sectors are not in Dell'Acqua et al.'s original sample (◆).
"""

import os
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D

# ── Figure palette (red / black / blue) ──────────────────────────────────────
INSIDE_BLUE     = "#1A6FAF"   # inside-frontier tasks and region
ADJ_BLUE        = "#A8C8E8"   # adjacency band fill (light blue)
INFER_BLUE      = "#0D4F7A"   # inferred points (darker blue)
FRONTIER_RED    = "#C0392B"   # actual jagged frontier line + outside tasks
NAIVE_BLACK     = "#1A1A1A"   # naïve smooth frontier line
SWISS_COFFEE    = "#EEECE1"   # background (brand, unchanged)
LIGHT_GREY      = "#BBBBBB"   # spines, zero reference

# ── Task classification (Dell'Acqua et al. 2023) ──────────────────────────────
# X positions place tasks along a "perceived AI-ease" axis ordered left to right
# from "most people would expect AI to handle this" to "most people would not."
# The SURPRISE is that the inside/outside classification violates this ordering
# in multiple places — that is the jagged frontier finding.
#
# Y values: AGGREGATE cluster means only.
#   Inside frontier aggregate: +0.40
#   Outside frontier aggregate: -0.19
#
# Inside tasks (AI raised performance ~+40%):
#   creative writing, persuasive communication, market sizing,
#   information synthesis, strategy ideation, report analysis

inside_tasks = [
    # (x_pos, y_agg, label)
    (0.10, +0.40, "Persuasive\nwriting"),
    (0.22, +0.40, "Email\ndrafting"),
    (0.43, +0.40, "Market\nsizing"),
    (0.55, +0.40, "Report\nsynthesis"),
    (0.66, +0.40, "Strategic\nideation"),   # <- SURPRISE: complex task, inside frontier
]

# Outside tasks (AI lowered performance ~-19%):
#   constrained quantitative tasks, niche domain tasks,
#   tasks requiring ground-truth or external-data verification

outside_tasks = [
    # (x_pos, y_agg, label)
    (0.32, -0.19, "Constrained\nquantitative"),   # <- SURPRISE: seemingly simple, outside
    (0.58, -0.19, "Niche domain\nknowledge"),
    (0.80, -0.19, "Ground-truth\nverification"),
]

# Inferred middle-skill positions (NOT Dell'Acqua et al. data)
# Based on structural task-layer analysis in this paper.
inferred_tasks = [
    # (x_pos, y_inferred, label, band)
    (0.74, -0.07, "Logistics\ncoordination ◆", "adjacent"),
    (0.90, -0.43, "HVAC\ndiagnosis ◆",         "outside"),
]

# ── Jagged frontier polyline ──────────────────────────────────────────────────
# ILLUSTRATIVE — shows the irregular inside/outside boundary across task types.
# Key visual: the frontier dips BELOW zero at the "constrained quantitative"
# task (X≈0.32), rises back above at synthesis/strategy (X≈0.55-0.66),
# then dips again at niche/ground-truth tasks.
# This irregularity IS the Dell'Acqua finding: inside/outside ≠ simple→complex.
frontier_pts = [
    (0.00, +0.03),
    (0.10, +0.06),   # persuasive writing region — above
    (0.22, +0.05),   # email drafting — above
    (0.30, -0.04),   # unexpected dip: constrained quant is OUTSIDE
    (0.36, -0.07),
    (0.43, +0.03),   # market sizing — back above
    (0.55, +0.06),   # synthesis — above
    (0.66, +0.04),   # strategy ideation — above (big surprise)
    (0.72, -0.02),   # transition zone
    (0.80, -0.07),   # niche domain / ground-truth — outside
    (0.90, -0.05),
    (1.00, -0.03),
]
fx = [p[0] for p in frontier_pts]
fy = [p[1] for p in frontier_pts]

# Naïve smooth frontier: what a monotonic-difficulty model would predict.
# Simple upward-sloping line: harder tasks → less AI-capable.
# Contrast with actual jagged frontier to make the irregularity visible.
import numpy as np
naive_x = np.linspace(0.0, 1.0, 200)
naive_y = 0.20 - 0.42 * naive_x   # crosses zero around x≈0.48

# ── Figure ────────────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 7))
fig.patch.set_facecolor(SWISS_COFFEE)
ax.set_facecolor(SWISS_COFFEE)

# Shaded regions
ax.axhspan(-0.15, 0.00, alpha=0.28, color=ADJ_BLUE,    zorder=0)  # adjacency band
ax.axhspan( 0.00, 0.68, alpha=0.10, color=INSIDE_BLUE, zorder=0)  # inside frontier

# Zero reference line
ax.axhline(0, color=LIGHT_GREY, linewidth=0.7, linestyle=':', zorder=1)

# Naïve smooth frontier
ax.plot(naive_x, naive_y, color=NAIVE_BLACK, linewidth=1.8, linestyle='--',
        alpha=0.55, zorder=2, label="Naïve smooth frontier (predicted)")

# Jagged frontier polyline (Dell'Acqua-derived classification pattern)
ax.plot(fx, fy, color=FRONTIER_RED, linewidth=2.5, linestyle='-',
        zorder=3, label="Actual frontier — jagged (Dell'Acqua et al., 2023)")

# Inside-frontier tasks
for x, y, label in inside_tasks:
    ax.scatter(x, y, color=INSIDE_BLUE, s=100, zorder=6, alpha=0.92,
               marker='o', linewidths=0)
    ax.annotate(label, (x, y), textcoords="offset points",
                xytext=(0, 11), ha='center', fontsize=8.0,
                color=INSIDE_BLUE, fontweight='semibold')

# Outside-frontier tasks
for x, y, label in outside_tasks:
    ax.scatter(x, y, color=FRONTIER_RED, s=100, zorder=6, alpha=0.92,
               marker='o', linewidths=0)
    ax.annotate(label, (x, y), textcoords="offset points",
                xytext=(0, -24), ha='center', fontsize=8.0,
                color=FRONTIER_RED, fontweight='semibold')

# Inferred middle-skill positions
inferred_colors = {"adjacent": INSIDE_BLUE, "outside": INFER_BLUE}
for x, y, label, band in inferred_tasks:
    ax.scatter(x, y, color=inferred_colors[band], s=100, zorder=6,
               marker='D', alpha=0.92, linewidths=0)
    offset = (8, 0) if band == "adjacent" else (8, -4)
    ax.annotate(label, (x, y), textcoords="offset points",
                xytext=offset, ha='left', fontsize=8.0,
                color=inferred_colors[band], style='italic')

# Surprise callout annotations
ax.annotate(
    "Surprise: complex strategy\ntask INSIDE frontier",
    xy=(0.66, 0.40), xytext=(0.52, 0.57),
    fontsize=7.5, color=INSIDE_BLUE, style='italic',
    arrowprops=dict(arrowstyle='->', color=INSIDE_BLUE, lw=1.1),
    ha='center'
)
ax.annotate(
    "Surprise: constrained\ntask OUTSIDE frontier",
    xy=(0.32, -0.19), xytext=(0.16, -0.32),
    fontsize=7.5, color=FRONTIER_RED, style='italic',
    arrowprops=dict(arrowstyle='->', color=FRONTIER_RED, lw=1.1),
    ha='center'
)

# Region labels (right margin) — axes-fraction coords so tight_layout measures them correctly
# ylim=(-0.60, 0.70), range=1.30: axes_y = (data_y + 0.60) / 1.30
ax.text(1.03, 0.769, "Inside frontier\n+40% avg gain\n(Q1/Q2)", fontsize=7.5,
        color=INSIDE_BLUE, va='center', ha='left', transform=ax.transAxes)
ax.text(1.03, 0.408, "Adjacency band\n(Q3/Q4)\ndesign chooses\ntrajectory",
        fontsize=7.5, color=INFER_BLUE, va='center', ha='left', transform=ax.transAxes)
ax.text(1.03, 0.315, "Outside frontier\n−19% avg loss", fontsize=7.5,
        color=FRONTIER_RED, va='center', ha='left', transform=ax.transAxes)
ax.text(1.03, 0.131, "Physical/relational\nfloor", fontsize=7.5,
        color=INFER_BLUE, va='center', ha='left', alpha=0.85, transform=ax.transAxes)

# ── Axes ──────────────────────────────────────────────────────────────────────
ax.set_xlim(-0.02, 1.16)
ax.set_ylim(-0.60, 0.70)

ax.set_ylabel("AI performance impact on worker output",
              fontsize=9.5, color='#333333', labelpad=10)
ax.yaxis.set_major_formatter(
    plt.FuncFormatter(lambda v, _: f"{v:+.0%}"))
ax.tick_params(axis='y', labelsize=8.5, color=LIGHT_GREY)

ax.set_xticks([0.22, 0.55, 0.85])
ax.set_xticklabels([
    "Structured cognitive\n(writing, communication, analysis)",
    "Unstructured cognitive\n(strategy, synthesis, judgment)",
    "Physical / relational\n(trades, ground-truth, embodied)"
], fontsize=8.5, color='#444444')
ax.tick_params(axis='x', length=0, pad=8)

for side, spine in ax.spines.items():
    if side in ('top', 'right'):
        spine.set_visible(False)
    else:
        spine.set_color(LIGHT_GREY)
        spine.set_linewidth(0.8)

# ── Legend ────────────────────────────────────────────────────────────────────
legend_elements = [
    Line2D([0], [0], color=FRONTIER_RED, linewidth=2.5,
           label="Actual frontier (jagged) — Dell'Acqua et al. (2023)"),
    Line2D([0], [0], color=NAIVE_BLACK, linewidth=1.8, linestyle='--', alpha=0.55,
           label="Naïve smooth frontier (expected)"),
    Line2D([0], [0], marker='o', color=INSIDE_BLUE, linestyle='none',
           markersize=8, label="Inside frontier — Dell'Acqua tasks (+40% agg.)"),
    Line2D([0], [0], marker='o', color=FRONTIER_RED, linestyle='none',
           markersize=8, label="Outside frontier — Dell'Acqua tasks (−19% agg.)"),
    mpatches.Patch(color=ADJ_BLUE, alpha=0.65,
                   label="Adjacency band (structural interpretation, this paper)"),
    Line2D([0], [0], marker='D', color=INSIDE_BLUE, linestyle='none',
           markersize=8, label="Middle-skill sectors — inferred (◆ not Dell'Acqua data)"),
]
ax.legend(handles=legend_elements, loc='lower left', fontsize=7.5,
          framealpha=0.92, facecolor=SWISS_COFFEE, edgecolor=LIGHT_GREY,
          handlelength=1.8)

# ── Title and caption ─────────────────────────────────────────────────────────
ax.set_title(
    "Figure 1.  The Jagged AI Frontier and Quadrant Positioning",
    fontsize=12, fontweight='bold', color='#1A1A1A', pad=14, loc='left'
)

fig.text(
    0.15, 0.01,
    "Source: Dell'Acqua et al. (2023).  Task Y values are aggregate cluster means (inside: +40%; outside: −19%); "
    "per-task performance scores are not published.  Frontier polyline is illustrative.  "
    "Adjacency band is a structural interpretation by the authors.  ◆ Logistics and HVAC are structural inferences; "
    "neither sector appears in Dell'Acqua et al.'s sample.",
    fontsize=6.5, color='#777777', va='bottom'
)

# ── Save ──────────────────────────────────────────────────────────────────────
# Explicit layout — do NOT use tight_layout or bbox_inches='tight'.
# Those cause the chart to shift left because they capture out-of-axes right labels
# and expand the bounding box asymmetrically.
# left/right are set to balance the y-axis label area against the right annotation text.
plt.subplots_adjust(left=0.15, right=0.80, bottom=0.14, top=0.93)

out_dir = "/opt/data/agentic-os-root/workspace/research_synthesis/figures"
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, "fig1_jagged_frontier.png")
plt.savefig(out_path, dpi=150, facecolor=SWISS_COFFEE)
plt.close()
print(f"Figure saved: {out_path}")
