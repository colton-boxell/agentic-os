# LFCS bank — Linux Foundation Certified Sysadmin

Starter question bank for LFCS. Six domains, ~5 authored questions each.

## Weight provenance

Domain weights in `test_bank.json` are **PROVISIONAL** (`metadata.provisional_weights: true`).
They follow the commonly cited LFCS domain split (Essential Commands 25,
Operation of Running Systems 20, User/Group Management 10, Networking 12,
Service Configuration 20, Storage Management 13) but were not confirmed against
the live exam guide. Recalibrate against the current Linux Foundation LFCS
domain breakdown before heavy drilling.

## Authoring

Same schema and rules as `red_seal/README.md` (all multiple_choice, balanced
option lengths so the correct answer is not the wordiest, explanation states the
reasoning). Bump `metadata.total_questions` and `last_updated` when adding
questions.
