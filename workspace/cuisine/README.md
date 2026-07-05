# cuisine/

**Role:** Recipe and ingredient source library. No upstream dependencies.

**Consumed by:** `../grocery_planning/scripts/` — when generating a meal plan, agents must query this directory for candidate recipes before producing output. Do not invent meals that do not exist here.

**Structure:**
```
cuisine/
  <cuisine>/        # one directory per culinary tradition
    <dish>.md       # one file per recipe
  index.md          # cross-cuisine index; query this first for discovery
```

**Agent instructions:**
- Read `index.md` to identify available dishes before selecting candidates for a plan.
- Each `<dish>.md` contains ingredients, quantities, and preparation notes. Extract ingredient lists and estimated cost inputs from these files.
- To add a new dish: create `<cuisine>/<dish>.md` following the existing format and update `index.md`.
- This directory is append-only for agents — do not delete or modify existing recipes without explicit user instruction.
