
## [Vera — 2026-07-22 | Source: code_audit.cass]
- social_post_pipeline.sh writes OUTPUT_FILE and PIPELINE_STATE without ensuring marketing/social_media directory exists.
- Monolithic script structure lacks modular functions for reviewer calls, synthesis, and publishing steps.
- Hardcoded paths and reviewer soul references not externalized to configuration file.
