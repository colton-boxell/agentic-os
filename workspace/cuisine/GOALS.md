# GOALS — cuisine

## Goal
Maintain a clean recipe and ingredient source library, organized one directory
per culinary tradition with a current cross-cuisine `index.md`, that
`grocery_planning` can query as ground truth so meal plans are built only from
real recipes.

## The automation loop is "done" when
The corpus is complete and self-consistent: `index.md` reflects every recipe,
each dish file is well-formed and discoverable, and `grocery_planning` can
resolve any planned meal to a real recipe here with no invented dishes. (This
is a content library — no cron automation is intended; "done" means coverage
and index freshness, not a running job.)
