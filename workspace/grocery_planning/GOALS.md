# GOALS — grocery_planning

## Goal
Generate a weekly meal plan and a de-duplicated grocery list from the `cuisine`
recipe corpus, respecting pantry exclusions and using cached PC Express prices,
so weekly food planning is effortless and cost-aware.

## The automation loop is "done" when
`generate_plan.py` runs on its weekly cron and produces the meal plan plus the
Quick Grocery List end-to-end — pulling candidate recipes from `cuisine`,
excluding pantry items, and pricing against the PC Express cache — with no
manual step.
