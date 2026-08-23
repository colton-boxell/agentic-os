# Design references

Inspiration sites to check before starting a new web build in this OS. Not a
style guide to copy wholesale — pull the specific technique that fits the
project's actual content, not the whole aesthetic.

## animejs.com

The official site for the Anime.js animation library — minimal, neutral
palette (black/gray/white), lets live code demos do the selling: rotation,
staggered grids, SVG morphing/motion paths, scroll-triggered playback,
draggable/spring interactions.

**When it applies:** the product itself is motion/interactivity (a tool,
a demo, a portfolio piece) — go as maximal as the demo needs to prove the
capability.

**When it doesn't:** a reading/content site (like Chinook Brief). Anime.js's
"wow" comes from motion being the point; on a long-form site that same
density would slow load and compete with the writing. Borrow the *technique*
(scroll-triggered reveal, staggered lists) at a fraction of the intensity —
CSS transitions + `IntersectionObserver` usually gets there without adding
the library at all. Reach for `gsap` (skill: `gsap-core` + friends, already
available, no new dependency to add) only when CSS/WAAPI genuinely can't do
it — SVG morphing, physics-based dragging.

## lovable.dev/templates

A template gallery — the polish is in restraint and information
architecture, not effects: consistent card grid, high-quality thumbnails,
benefit-focused copy per card, clear category/filter hierarchy, subtle hover
states. High contrast, clean type hierarchy (name > description > tag).

**When it applies:** any page with a grid of repeated items — post archives,
project lists, product cards, template galleries. This is the default to
reach for over animejs's density: card lift/accent-bar on hover, staggered
scroll-reveal, consistent sizing/spacing across the grid.

**Applied so far:** `workspace/chinook_site` archive/index entry-list — hover
accent bar + background tint + slight translate, staggered
`IntersectionObserver` reveal, all CSS/vanilla JS (no framework, near-zero
weight), gated behind `prefers-reduced-motion` and a `.js`-class guard so the
list is never hidden if the reveal script fails to run.

## Working rule

Static/content sites in this OS run through a single VPS with no CDN — this
doesn't change what's *safe* to build (animation cost is entirely
client-side, browser-borne, not server load), but it does mean page weight
matters for real-world load time. Prefer CSS/Web Animations API first;
reach for a JS animation library only when the effect genuinely needs one.
