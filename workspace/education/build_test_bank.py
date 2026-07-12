#!/usr/bin/env python3
"""
Build test_bank.json from agent-extracted PDF question data plus
hardcoded transformer connections questions (with answers determined manually).
Run: python3 build_test_bank.py
"""

import json, re, os, datetime

# Bank lives in the Period 3 subdirectory since the 2026-07-05 workspace migration
NAIT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "3rd_period_electrical")

# ── Weights from weights.yaml ────────────────────────────────────────────────
WEIGHTS = {
    "three phase systems": 2,
    "three phase wye connection": 8,
    "three phase delta connection": 8,
    "three phase delta-wye connection": 3,
    "three phase power analysis": 3,
    "three phase power factor correction": 3,
    "direct current machine": 6,
    "alternators": 6,
    "synchronous motors": 6,
    "single phase transformer operation": 4,
    "autotransformers": 2,
    "three phase transformers objectives 1 through 7": 5,
    "energy measurements": 3,
    "three phase induction motors": 6,
    "operation of three phase induction motors": 6,
    "three phase motors and starters": 8,
    "variable frequency drives": 6,
    "grounding and bonding": 2,
    "protection and controls": 4,
    "substation and submersible pump installation": 1,
    "capacitor and transformer installations": 2,
    "individual motors": 2,
    "motor banks": 2,
}

# ── PDF → section mapping ────────────────────────────────────────────────────
PDF_TO_SECTION = {
    "three_phase_principles.pdf":                       "three phase systems",
    "three_phase_wye_connections.pdf":                  "three phase wye connection",
    "three_phase_delta_connections.pdf":                "three phase delta connection",
    "three_phase_delta_wye_connection.pdf":             "three phase delta-wye connection",
    "three_phase_power_analysis.pdf":                   "three phase power analysis",
    "three_phase_power_factor_correction.pdf":          "three phase power factor correction",
    "synchronous_motors.pdf":                           "synchronous motors",
    "transformer_operation.pdf":                        "single phase transformer operation",
    "transformer_connections_1_2.pdf":                  "three phase transformers objectives 1 through 7",
    "transformer_connections_3_5.pdf":                  "three phase transformers objectives 1 through 7",
    "transformer_connections_4_6.pdf":                  "three phase transformers objectives 1 through 7",
    "transformer_connections_7.pdf":                    "three phase transformers objectives 1 through 7",
    "three_phase_inductions_motors.pdf":                "operation of three phase induction motors",
    "three_phase_motors_and_starters.pdf":              "three phase motors and starters",
    "variable_frequency_drive.pdf":                     "variable frequency drives",
    "substation_and_subermersible_pump_installation.pdf": "substation and submersible pump installation",
}

# ── Transformer connections questions (answers added from PDF review) ─────────
TC_QUESTIONS = [
    # ── tc12: Objective 1 & 2 ─────────────────────────────────────────────────
    {
        "id": "tc12_001", "type": "multiple_choice", "points": 1,
        "question": "Three 4 kVA, 2400-120/240 V transformers are connected wye/wye. What is the secondary line voltage if the transformer secondary windings are connected in parallel?",
        "options": {"a": "120 V", "b": "208 V", "c": "138.5 V", "d": "240 V"},
        "answer": "b",
        "explanation": "Parallel secondary windings → 120 V per phase. Wye secondary: Vline = 120 × √3 = 208 V.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_002", "type": "true_false", "points": 1,
        "question": "A wye/wye transformer connection prevents harmonic currents in the supply lines.",
        "options": {"a": "True", "b": "False"},
        "answer": "b",
        "explanation": "Wye/wye transformers do NOT suppress harmonics. A delta winding is required to circulate third-harmonic currents internally.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_003", "type": "calculation", "points": 1,
        "question": "A 600 V, three-phase, four-wire system feeds a wye/wye transformer bank. Each transformer: 50 kVA, voltage ratio 2.5:1. A 35 kW, balanced, three-phase, 0.7 pf load is connected to the secondary. Calculate the primary phase current.",
        "options": {"a": "48.1 A", "b": "34.3 A", "c": "120.3 A", "d": "19.2 A"},
        "answer": "a",
        "explanation": "Vph_primary = 600/√3 = 346.4 V; S = 35k/0.7 = 50 kVA; I_sec = 50k/(√3×240) = 120.3 A; I_prim = 120.3/2.5 = 48.1 A.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_004", "type": "calculation", "points": 1,
        "question": "A three-phase four-wire system feeds a wye-wye transformer with ratio 0.577:1 and secondary line voltage 208 V. Determine the primary line voltage.",
        "options": {"a": "120 V", "b": "208 V", "c": "360 V", "d": "416 V"},
        "answer": "a",
        "explanation": "Vline_primary = Vline_secondary × turns_ratio = 208 × 0.577 = 120 V (step-up bank).",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_005", "type": "calculation", "points": 1,
        "question": "A 600 V, three-phase, four-wire wye/wye bank. Each transformer: 150 kVA, ratio 2.5:1. Load: 30 kW, balanced, three-phase, 0.7 pf. Calculate the secondary phase current.",
        "options": {"a": "103.1 A", "b": "41.2 A", "c": "72.2 A", "d": "120.3 A"},
        "answer": "a",
        "explanation": "S = 30k/0.7 = 42.86 kVA; Vsec_line = (600/√3)/2.5 × √3 = 240 V; I_sec = 42,857/(√3×240) = 103.1 A.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_006", "type": "calculation", "points": 3,
        "question": "Three 15 kVA, 277-120 V single-phase transformers are supplied from a 277/480 V source in wye/wye (Fig 4.1). Calculate: primary line current, secondary line current, secondary line voltage.",
        "options": {
            "a": "54.2 A / 125 A / 208 V",
            "b": "31.3 A / 125 A / 120 V",
            "c": "54.2 A / 72.2 A / 208 V",
            "d": "31.3 A / 72.2 A / 120 V"
        },
        "answer": "a",
        "explanation": "I_prim = 15k/277 = 54.2 A; I_sec = 15k/120 = 125 A; Vsec_line = 120×√3 = 208 V.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_007", "type": "calculation", "points": 4,
        "question": "Three 80 kVA, 13,800-120 V transformers connected wye/wye as a step-down bank at full load unity pf. Calculate: primary line voltage, secondary line voltage, primary line current, secondary line current.",
        "options": {
            "a": "23,900 V / 208 V / 5.80 A / 666.7 A",
            "b": "13,800 V / 120 V / 5.80 A / 666.7 A",
            "c": "23,900 V / 120 V / 3.35 A / 384.9 A",
            "d": "13,800 V / 208 V / 10.0 A / 1155 A"
        },
        "answer": "a",
        "explanation": "Vline_prim = 13,800×√3 = 23,900 V; Vline_sec = 120×√3 = 208 V; I_prim = 80k/13,800 = 5.80 A; I_sec = 80k/120 = 666.7 A.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_008", "type": "true_false", "points": 1,
        "question": "A delta-delta connected transformer cannot be used to feed an unbalanced load.",
        "options": {"a": "True", "b": "False"},
        "answer": "b",
        "explanation": "Delta-delta transformers CAN supply unbalanced loads; this is one of their operational advantages.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_009", "type": "true_false", "points": 1,
        "question": "The conductors of each individual single-phase transformer in a delta/delta bank must be the same size as the line conductors feeding the bank.",
        "options": {"a": "True", "b": "False"},
        "answer": "b",
        "explanation": "In delta, phase current = line current/√3, so transformer conductors carry only 57.7% of the line current and can be smaller.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_010", "type": "calculation", "points": 2,
        "question": "Three single-phase delta/delta step-down transformers, each 150 kVA, 4160-240 V. Load: 110 kW, balanced, 0.7 pf. Calculate primary line current and primary phase current.",
        "options": {
            "a": "21.8 A line / 12.6 A phase",
            "b": "12.6 A line / 21.8 A phase",
            "c": "37.7 A line / 21.8 A phase",
            "d": "37.7 A line / 12.6 A phase"
        },
        "answer": "a",
        "explanation": "S = 110k/0.7 = 157.1 kVA; I_line = 157,143/(√3×4160) = 21.8 A; I_phase = 21.8/√3 = 12.6 A (delta).",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_011", "type": "calculation", "points": 1,
        "question": "A 480 V, three-phase, three-wire delta/delta bank. Each transformer: 75 kVA, ratio 2:1. Load: 40 kW, balanced, 0.7 pf. Calculate secondary phase current.",
        "options": {"a": "79.4 A", "b": "137.5 A", "c": "45.8 A", "d": "26.5 A"},
        "answer": "a",
        "explanation": "Vsec_line = 480/2 = 240 V; S = 40k/0.7 = 57.14 kVA; I_sec_line = 57,143/(√3×240) = 137.5 A; I_sec_phase = 137.5/√3 = 79.4 A (delta).",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_012", "type": "calculation", "points": 1,
        "question": "The primary line voltage of three delta/delta transformers is 13.8 kV. Voltage ratio is 3.5:1. What is the secondary line voltage?",
        "options": {"a": "3943 V", "b": "2400 V", "c": "4800 V", "d": "48,300 V"},
        "answer": "a",
        "explanation": "Delta/delta: Vsec_line = Vprim_line / turns_ratio = 13,800/3.5 = 3943 V.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_013", "type": "multiple_choice", "points": 1,
        "question": "How can the secondary connections of three single-phase transformers in a delta configuration be tested for proper polarities?",
        "options": {
            "a": "Place an ammeter in series with a primary phase winding and energize the circuit.",
            "b": "Energizing the circuit and testing the phase voltage.",
            "c": "Open one corner of the delta and install an ammeter at that point and energize the circuit.",
            "d": "Open one corner of the delta and place a voltmeter at that point and energize the circuit."
        },
        "answer": "d",
        "explanation": "The standard safe method: open one delta corner, connect a voltmeter. Correct polarity → voltage ≈ 0 V. Reversed winding → voltage ≈ 2× phase voltage.",
        "_source": "transformer_connections_1_2.pdf"
    },
    {
        "id": "tc12_014", "type": "multiple_choice", "points": 1,
        "question": "Before closing the last corner of the secondary windings of a delta/delta bank, the voltage measured across the open corner is twice the expected phase voltage. What is the probable cause?",
        "options": {
            "a": "The primary applied voltage is lower than the rated primary voltage.",
            "b": "One transformer secondary has an open circuit.",
            "c": "The secondary connection of one transformer is reversed.",
            "d": "This is an expected reading."
        },
        "answer": "c",
        "explanation": "Reversed polarity on one secondary causes the voltages to add instead of cancel, resulting in 2× phase voltage at the open corner.",
        "_source": "transformer_connections_1_2.pdf"
    },
    # ── tc35: Objective 3 & 5 ─────────────────────────────────────────────────
    {
        "id": "tc35_001", "type": "multiple_choice", "points": 1,
        "question": "What is the phase displacement between V_BC on the primary and V_BC on the secondary of a wye/delta transformer bank?",
        "options": {"a": "0°", "b": "30°", "c": "60°", "d": "120°"},
        "answer": "b",
        "explanation": "Standard wye/delta (or delta/wye) transformer banks produce a 30° phase displacement between primary and secondary line voltages.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_002", "type": "calculation", "points": 1,
        "question": "Three transformers, ratio 5:1, wye/delta. Secondary is 240 V, three-phase, delta-connected load. What is the required primary line voltage?",
        "options": {"a": "2079 V", "b": "1200 V", "c": "4157 V", "d": "693 V"},
        "answer": "a",
        "explanation": "Delta sec: Vsec_phase = 240 V; Vprim_phase (wye) = 240×5 = 1200 V; Vprim_line = 1200×√3 = 2079 V.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_003", "type": "calculation", "points": 1,
        "question": "Delta-connected secondaries supply 240 V, secondary line current 216 A, transformer turns ratio 10:1, wye-connected primary. Calculate the primary line current.",
        "options": {"a": "12.47 A", "b": "21.6 A", "c": "124.7 A", "d": "7.2 A"},
        "answer": "a",
        "explanation": "I_sec_phase (delta) = 216/√3 = 124.7 A; I_prim_phase = 124.7/10 = 12.47 A; wye: I_line = I_phase = 12.47 A.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_004", "type": "calculation", "points": 1,
        "question": "Three multi-winding 15 kVA, 120/240-240/480 V transformers connected wye/delta to supply a 480 V three-phase load. Primary windings are in parallel. Calculate the primary line voltage.",
        "options": {"a": "208 V", "b": "120 V", "c": "415 V", "d": "480 V"},
        "answer": "a",
        "explanation": "Primary in parallel → each winding at 120 V. Delta sec at 480 V → ratio = 1/4. Vph_prim = 120 V; Vline_prim (wye) = 120×√3 = 208 V.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_005", "type": "calculation", "points": 1,
        "question": "A 600 V, three-phase, four-wire system feeds a wye/delta transformer bank. Each transformer has a voltage ratio of 2:1. Calculate the secondary line voltage.",
        "options": {"a": "173.2 V", "b": "300 V", "c": "346.4 V", "d": "1039 V"},
        "answer": "a",
        "explanation": "Vprim_phase (wye) = 600/√3 = 346.4 V; Vsec_phase = 346.4/2 = 173.2 V; delta sec: Vsec_line = Vsec_phase = 173.2 V.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_006", "type": "calculation", "points": 1,
        "question": "A three-phase bank is connected wye primary, delta secondary. Turns ratio 2:1. The load requires a secondary line voltage of 240 V. Calculate the primary line voltage.",
        "options": {"a": "831 V", "b": "480 V", "c": "416 V", "d": "1386 V"},
        "answer": "a",
        "explanation": "Vsec_phase (delta) = 240 V; Vprim_phase = 240×2 = 480 V; Vline_prim (wye) = 480×√3 = 831 V.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_007", "type": "calculation", "points": 1,
        "question": "The primary current to a wye/delta bank is 30 A on a 347/600 V supply. Calculate the secondary line current if a balanced delta-connected load requires 120 V.",
        "options": {"a": "150.3 A", "b": "86.75 A", "c": "30 A", "d": "52.0 A"},
        "answer": "a",
        "explanation": "S = √3×600×30 = 31,177 VA; I_sec_line = 31,177/(√3×120) = 150.3 A.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_008", "type": "calculation", "points": 2,
        "question": "Three 50 kVA, 8000-240 V single-phase transformers are connected wye/delta (Fig 4.3) at rated load. Calculate: primary line current, secondary line current.",
        "options": {
            "a": "6.25 A / 360.8 A",
            "b": "6.25 A / 208.3 A",
            "c": "10.83 A / 360.8 A",
            "d": "10.83 A / 624.5 A"
        },
        "answer": "a",
        "explanation": "I_prim = 50k/8000 = 6.25 A (wye, line=phase); I_sec_phase = 50k/240 = 208.3 A; I_sec_line = 208.3×√3 = 360.8 A (delta).",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_009", "type": "calculation", "points": 2,
        "question": "Three 25 kVA, 347-240 V single-phase transformers connected wye/delta (Fig 4.3) at rated load. Calculate: primary line voltage, primary line current.",
        "options": {
            "a": "600 V / 72.0 A",
            "b": "347 V / 72.0 A",
            "c": "600 V / 41.6 A",
            "d": "415 V / 41.6 A"
        },
        "answer": "a",
        "explanation": "Vline_prim = 347×√3 = 600 V; I_prim = 25k/347 = 72.0 A (wye, line=phase).",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_010", "type": "true_false", "points": 1,
        "question": "The neutral on the secondaries of a delta-wye bank of transformers is grounded to minimize any potential phase difference to ground.",
        "options": {"a": "True", "b": "False"},
        "answer": "a",
        "explanation": "Grounding the wye secondary neutral establishes a fixed reference potential, minimizing voltage stress between conductors and ground.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_011", "type": "true_false", "points": 1,
        "question": "A delta/wye transformer bank does not have third harmonic current problems on the primary supply lines of the transformer bank.",
        "options": {"a": "True", "b": "False"},
        "answer": "a",
        "explanation": "The delta primary winding provides a closed path for third-harmonic currents to circulate internally, preventing them from appearing in the supply lines.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_012", "type": "true_false", "points": 1,
        "question": "The primary and secondary line voltages of a delta-wye 3-phase transformer are in phase with each other.",
        "options": {"a": "True", "b": "False"},
        "answer": "b",
        "explanation": "Delta/wye (and wye/delta) banks produce a 30° phase displacement between primary and secondary line voltages.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_013", "type": "true_false", "points": 1,
        "question": "If the polarity of one of the secondary windings in a delta-wye bank is reversed, the correct three-phase line voltages are still available.",
        "options": {"a": "True", "b": "False"},
        "answer": "b",
        "explanation": "Reversing one secondary polarity destroys voltage symmetry; the three-phase voltages become unequal and phase-displaced incorrectly.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_014", "type": "calculation", "points": 1,
        "question": "Three single-phase transformers with voltage ratios of 4:1 are connected as a step-down bank. A 240 V, three-phase wye load is connected to the wye-connected secondary. What is the required primary phase voltage?",
        "options": {"a": "554.3 V", "b": "960 V", "c": "138.6 V", "d": "240 V"},
        "answer": "a",
        "explanation": "Vsec_phase (wye) = 240/√3 = 138.6 V; Vprim_phase = 138.6×4 = 554.3 V.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_015", "type": "calculation", "points": 1,
        "question": "The primary line current in a delta/wye connected transformer bank is 22 A on a 600 V supply. Calculate the secondary line current if a wye-connected load requires a phase voltage of 120 V.",
        "options": {"a": "63.5 A", "b": "22.0 A", "c": "38.1 A", "d": "110.3 A"},
        "answer": "a",
        "explanation": "S = √3×600×22 = 22,862 VA; Vsec_line = 120×√3 = 207.8 V; I_sec_line = 22,862/(√3×207.8) = 63.5 A.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_016", "type": "calculation", "points": 1,
        "question": "Three 50 kVA, 480-120 V single-phase transformers are connected delta/wye as a step-down bank (Fig 4.5). Calculate the primary line current at full load.",
        "options": {"a": "180.4 A", "b": "104.2 A", "c": "312.5 A", "d": "60.1 A"},
        "answer": "a",
        "explanation": "Delta primary: I_prim_phase = 50k/480 = 104.2 A; I_prim_line = 104.2×√3 = 180.4 A.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_017", "type": "calculation", "points": 1,
        "question": "Three single-phase transformers with voltage ratios of 1:1 are connected as a delta/wye transformer bank. The line voltage supplying the bank is 480 V. Determine the secondary line voltage.",
        "options": {"a": "831 V", "b": "480 V", "c": "277 V", "d": "960 V"},
        "answer": "a",
        "explanation": "Delta prim: Vprim_phase = 480 V; ratio 1:1 → Vsec_phase = 480 V (wye); Vsec_line = 480×√3 = 831 V.",
        "_source": "transformer_connections_3_5.pdf"
    },
    {
        "id": "tc35_018", "type": "multiple_choice", "points": 1,
        "question": "Three transformers with voltage ratios of 5:1 must provide a secondary line voltage of 208 V from a 600 V source. Which connection is correct?",
        "options": {
            "a": "H windings in wye, X windings in wye.",
            "b": "H windings in delta, X windings in wye.",
            "c": "X windings in delta, H windings in delta.",
            "d": "H windings in wye, X windings in delta."
        },
        "answer": "b",
        "explanation": "Delta prim at 600 V: Vprim_phase = 600 V; Vsec_phase = 600/5 = 120 V; wye sec: Vsec_line = 120×√3 = 208 V. ✓",
        "_source": "transformer_connections_3_5.pdf"
    },
    # ── tc46: Objective 4 & 6 ─────────────────────────────────────────────────
    {
        "id": "tc46_001", "type": "true_false", "points": 1,
        "question": "A standard three-phase, four-wire panel may be used with the three-phase four-wire delta system.",
        "options": {"a": "True", "b": "False"},
        "answer": "b",
        "explanation": "Standard four-wire panels are designed for wye systems. In a four-wire delta, the 'wild leg' is approximately 208 V to neutral, incompatible with standard 120/240 V panels.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_002", "type": "true_false", "points": 1,
        "question": "A four-wire delta system with secondary voltage of 120/240 V supplies a single-phase panel and a three-phase panel. A 120 V receptacle circuit cannot be fed from the three-phase panel.",
        "options": {"a": "True", "b": "False"},
        "answer": "b",
        "explanation": "120 V circuits CAN be fed from the two phases connected to the grounded (center-tap) winding. Only the wild leg (≈208 V to neutral) cannot supply 120 V loads.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_003", "type": "multiple_choice", "points": 1,
        "question": "What is the commonly used colour of the conductor that is grounded at the mid-point of one phase of a four-wire delta system?",
        "options": {"a": "Black", "b": "White", "c": "Blue", "d": "Red"},
        "answer": "b",
        "explanation": "Per CEC, the grounded conductor (neutral) is identified with white or grey insulation.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_004", "type": "multiple_choice", "points": 1,
        "question": "A four-wire delta transformer bank feeds a balanced three-phase load and a single-phase load between phase B and phase C. How do the three primary line currents compare?",
        "options": {
            "a": "It would be the difference between the three-phase current and the single-phase current.",
            "b": "They are balanced.",
            "c": "They are unbalanced.",
            "d": "This would cause a short circuit between phase B and phase C."
        },
        "answer": "c",
        "explanation": "Adding a single-phase load on only B-C unbalances the loading; the three primary line currents are therefore unequal.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_005", "type": "multiple_choice", "points": 1,
        "question": "A single-phase, three-wire panelboard is connected to the secondary of a four-wire delta transformer bank. What connections are made at the transformer bank for the single-phase panel?",
        "options": {"a": "B, C, N", "b": "A, B, N", "c": "A, B, C", "d": "A, C, N"},
        "answer": "b",
        "explanation": "The neutral (N) is the midpoint tap of the A-B winding. Conductors A and B are each 120 V to neutral; C is the wild leg at ≈208 V to neutral. Single-phase 120/240 V service uses A, B, N.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_006", "type": "calculation", "points": 1,
        "question": "Three single-phase, 600-120/240 V transformers are connected as a delta/four-wire delta step-down bank. A 30 kW single-phase heater load is connected between phase B and phase C. Calculate the heater current.",
        "options": {"a": "125 A", "b": "250 A", "c": "72.2 A", "d": "43.3 A"},
        "answer": "a",
        "explanation": "B-C line voltage = 240 V (delta). I = P/V = 30,000/240 = 125 A.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_007", "type": "true_false", "points": 1,
        "question": "Three single-phase transformers are connected as a step-down transformer bank (Fig 4.4). The equation for calculating the phase voltage is Phase Voltage = Line Voltage ÷ √3.",
        "options": {"a": "True", "b": "False"},
        "answer": "a",
        "explanation": "Fig 4.4 shows a delta/wye bank. For the wye secondary: Vphase = Vline/√3. This is correct.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_008", "type": "multiple_choice", "points": 1,
        "question": "Three single-phase 240/480-120/240 V transformers are required for a delta/four-wire delta bank. Supply voltage is 480 V. What are the correct winding connections?",
        "options": {
            "a": "H windings in parallel, X windings in parallel.",
            "b": "H windings in series, X windings in series.",
            "c": "H windings in parallel, X windings in series.",
            "d": "H windings in series, X windings in parallel."
        },
        "answer": "b",
        "explanation": "Primary 480 V → H in series (240+240=480 V). Secondary delta at 240 V with center tap → X in series (120+120=240 V).",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_009", "type": "multiple_choice", "points": 1,
        "question": "A 150 kVA three-phase balanced load is connected to an open delta/open delta transformer bank. What is the minimum kVA rating of each transformer?",
        "options": {"a": "50 kVA", "b": "57.7 kVA", "c": "75 kVA", "d": "86.6 kVA"},
        "answer": "d",
        "explanation": "Open delta output = √3 × S_each; S_each = 150/√3 = 86.6 kVA minimum.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_010", "type": "multiple_choice", "points": 1,
        "question": "Two 10 kVA transformers are connected as an open delta/open delta transformer bank. What is the total output capacity of the bank?",
        "options": {"a": "8.66 kVA", "b": "17.32 kVA", "c": "20.0 kVA", "d": "25.98 kVA"},
        "answer": "b",
        "explanation": "Open delta capacity = √3 × S_each = √3 × 10 = 17.32 kVA.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_011", "type": "multiple_choice", "points": 1,
        "question": "Three 30 kVA single-phase transformers are connected as a delta/delta bank. One transformer burns out and is removed. What is the maximum kVA load that can be safely connected to the remaining open delta bank?",
        "options": {"a": "15.0", "b": "34.8", "c": "52.0", "d": "60.0"},
        "answer": "c",
        "explanation": "Open delta with two 30 kVA transformers: capacity = √3 × 30 = 52.0 kVA.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_012", "type": "multiple_choice", "points": 1,
        "question": "Two 15 kVA transformers are connected in an open delta/open delta connection. What is the total output capacity of the transformer bank?",
        "options": {"a": "7.5 kVA", "b": "17.3 kVA", "c": "26.0 kVA", "d": "30 kVA"},
        "answer": "c",
        "explanation": "Open delta: √3 × 15 = 25.98 kVA ≈ 26.0 kVA.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_013", "type": "true_false", "points": 1,
        "question": "The secondary line voltage is the same as the secondary phase voltage in a delta/delta transformer bank.",
        "options": {"a": "True", "b": "False"},
        "answer": "a",
        "explanation": "In a delta connection, line voltage equals phase voltage (Vline = Vphase); no √3 factor applies.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_014", "type": "multiple_choice", "points": 1,
        "question": "Two 600-240 V single-phase transformers have a maximum calculated secondary current of 15.0 A each (Fig 4.6 open delta). What is the output capacity of the transformer bank?",
        "options": {"a": "3118 VA", "b": "3600 VA", "c": "6235 VA", "d": "7200 VA"},
        "answer": "c",
        "explanation": "Open delta: S = √3 × Vsec × I_transformer = √3 × 240 × 15 = 6235 VA.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_015", "type": "multiple_choice", "points": 1,
        "question": "Open delta bank (Fig 4.6). Primary line voltage 480 V, turns ratio 2:1, primary line current 10 A. What is the calculated phase current of the load?",
        "options": {"a": "5.77 A", "b": "10 A", "c": "11.55 A", "d": "20 A"},
        "answer": "c",
        "explanation": "I_prim_phase (delta) = 10/√3 = 5.77 A; I_sec_phase = 5.77×2 = 11.55 A (secondary phase = load phase current in open delta).",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_016", "type": "calculation", "points": 1,
        "question": "A 180 kW, 2300 V, three-phase balanced load at unity pf is connected to an open delta/open delta bank. Primary line voltage is 23,000 V. Calculate the transformer bank primary phase current.",
        "options": {"a": "4.52 A", "b": "2.61 A", "c": "7.83 A", "d": "45.18 A"},
        "answer": "a",
        "explanation": "S_per_transformer = 180k/√3 = 103.9 kVA; I_prim_phase = 103,923/23,000 = 4.52 A.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_017", "type": "calculation", "points": 1,
        "question": "A 140 kW, 2300 V, three-phase balanced load at unity pf is connected to an open delta/open delta bank. Primary line voltage 23,000 V. Calculate the transformer bank secondary phase current.",
        "options": {"a": "35.14 A", "b": "60.87 A", "c": "20.29 A", "d": "80.83 A"},
        "answer": "a",
        "explanation": "S_per_transformer = 140k/√3 = 80.83 kVA; I_sec_phase = 80,830/2300 = 35.14 A.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_018", "type": "calculation", "points": 1,
        "question": "A 180 kW, 2300 V, three-phase balanced load at unity pf is connected to an open delta/open delta bank. Primary line voltage 480,000 V. Calculate the minimum kVA rating of each transformer.",
        "options": {"a": "103.9 kVA", "b": "60 kVA", "c": "180 kVA", "d": "90 kVA"},
        "answer": "a",
        "explanation": "S_per_transformer = S_total/√3 = 180,000/√3 = 103,923 VA ≈ 103.9 kVA.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_019a", "type": "calculation", "points": 2,
        "question": "Two 600-240 V step-down transformers supply a balanced 26 kVA delta-connected resistive load (Fig 4.6 open delta). What is the phase current of the load?",
        "options": {"a": "36.1 A", "b": "62.5 A", "c": "108.3 A", "d": "18.0 A"},
        "answer": "a",
        "explanation": "Delta load: I_phase = S/(3×Vphase) = 26,000/(3×240) = 36.1 A.",
        "_source": "transformer_connections_4_6.pdf"
    },
    {
        "id": "tc46_019b", "type": "calculation", "points": 2,
        "question": "Two 600-240 V step-down transformers supply a balanced 26 kVA delta-connected resistive load (Fig 4.6 open delta). What is the secondary phase current of each transformer?",
        "options": {"a": "62.5 A", "b": "36.1 A", "c": "31.25 A", "d": "108.3 A"},
        "answer": "a",
        "explanation": "S_per_transformer = 26k/√3 = 15,011 VA; I_transformer = 15,011/240 = 62.5 A. (Each transformer carries more than the load phase current in open delta.)",
        "_source": "transformer_connections_4_6.pdf"
    },
    # ── tc7: Objective 7 ──────────────────────────────────────────────────────
    {
        "id": "tc7_001", "type": "multiple_choice", "points": 1,
        "question": "According to the CEC, what is a required component(s) in an ungrounded system?",
        "options": {
            "a": "A ground fault circuit interrupter.",
            "b": "A ground fault detection device.",
            "c": "Overload protection.",
            "d": "Multiple overcurrent devices."
        },
        "answer": "b",
        "explanation": "CEC Rule 10-106 requires an approved ground fault detection device on ungrounded systems so that the first ground fault can be located before a second fault creates a phase-to-phase fault.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_002", "type": "multiple_choice", "points": 1,
        "question": "Which system would have the highest ground fault current?",
        "options": {
            "a": "A low resistance NGR system.",
            "b": "A high resistance NGR system.",
            "c": "A solidly grounded system.",
            "d": "An ungrounded system."
        },
        "answer": "c",
        "explanation": "In a solidly grounded system the neutral is tied directly to ground, providing the lowest impedance fault path and therefore the highest fault current.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_003", "type": "multiple_choice", "points": 1,
        "question": "What is the resistance of an NGR that is rated for 2400 V, 240 A at 10 seconds?",
        "options": {"a": "1 Ω", "b": "10 Ω", "c": "50 Ω", "d": "100 Ω"},
        "answer": "b",
        "explanation": "R = V/I = 2400/240 = 10 Ω.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_004", "type": "multiple_choice", "points": 1,
        "question": "How many faults to ground are required to trip the overcurrent device in an ungrounded system?",
        "options": {"a": "1", "b": "2", "c": "3", "d": "4"},
        "answer": "b",
        "explanation": "The first fault to ground in an ungrounded system produces no current (no return path). A second fault to a different phase creates a phase-to-phase fault that trips the overcurrent device.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_005", "type": "multiple_choice", "points": 1,
        "question": "Which device measures the ground fault current in an impedance grounded system?",
        "options": {
            "a": "Power circuit breaker",
            "b": "Current transformer",
            "c": "A three-bulb ground fault detector",
            "d": "Neutral grounding resistor"
        },
        "answer": "b",
        "explanation": "A current transformer (window or toroidal CT) installed around the grounding conductor measures the fault current flowing in the NGR circuit.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_006", "type": "multiple_choice", "points": 1,
        "question": "Why does the CEC require a ground fault detection device in an ungrounded system?",
        "options": {
            "a": "To provide overcurrent protection.",
            "b": "To provide overload protection.",
            "c": "To notify maintenance staff of a ground fault condition.",
            "d": "To minimize any potential difference to earth."
        },
        "answer": "c",
        "explanation": "Because the first fault does not trip the breaker, maintenance staff must be alerted to locate and clear the fault before a second fault causes a dangerous phase-to-phase fault.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_007", "type": "multiple_choice", "points": 1,
        "question": "Which of the following systems would have the greatest possible arc blast if a ground fault occurs in one of the phases?",
        "options": {
            "a": "Solidly grounded system",
            "b": "Ungrounded system",
            "c": "High resistance grounding system",
            "d": "Low resistance grounding system"
        },
        "answer": "a",
        "explanation": "Solidly grounded systems provide the lowest impedance fault path, allowing the highest fault current and therefore the greatest arc-flash energy.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_008", "type": "multiple_choice", "points": 1,
        "question": "What application would typically use an impedance grounding system?",
        "options": {
            "a": "A new house",
            "b": "An old office building",
            "c": "A new refinery",
            "d": "A new restaurant"
        },
        "answer": "c",
        "explanation": "Industrial process facilities (refineries, chemical plants) use high-resistance grounding to allow continued operation after the first ground fault while personnel locate and clear it.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_009", "type": "multiple_choice", "points": 1,
        "question": "A plant uses an impedance grounded system that does not serve line-to-neutral loads, designed so maintenance staff can correct a ground fault without tripping the system. According to the CEC, what is the maximum allowed fault current?",
        "options": {"a": "0.1 A", "b": "1 A", "c": "10 A", "d": "100 A"},
        "answer": "b",
        "explanation": "For a high-resistance grounded system per CEC, the maximum ground fault current is limited to 1 A to minimize damage while permitting detection.",
        "_source": "transformer_connections_7.pdf"
    },
    {
        "id": "tc7_010", "type": "multiple_choice", "points": 1,
        "question": "A ground fault detector on an ungrounded delta system indicates Phase C is grounded. What would happen if Phase B also gets grounded?",
        "options": {
            "a": "The plant will only operate with two phases.",
            "b": "The plant can keep running but will have two faults.",
            "c": "A line-to-line fault occurs that will trip the power circuit breaker.",
            "d": "Some of the loads will have to be de-energized to prevent overloading."
        },
        "answer": "c",
        "explanation": "Two simultaneous ground faults on different phases in an ungrounded system create a line-to-line fault through the ground path, producing high fault current that trips the circuit breaker.",
        "_source": "transformer_connections_7.pdf"
    },
]


# ── Figure registry: question_id → (pdf_file, 0-based page index) ─────────────
FIGURE_REGISTRY = {
    # three_phase_wye_connections.pdf
    "tpw_006":  ("three_phase_wye_connections.pdf", 2),   # Fig 3.1
    "tpw_009":  ("three_phase_wye_connections.pdf", 4),   # Fig 3.1
    "tpw_014":  ("three_phase_wye_connections.pdf", 6),   # Fig 16
    "tpw_015":  ("three_phase_wye_connections.pdf", 7),   # Fig 3.1
    "tpw_016":  ("three_phase_wye_connections.pdf", 8),   # Fig 16a
    "tpw_017":  ("three_phase_wye_connections.pdf", 9),   # Fig 16a
    "tpw_023":  ("three_phase_wye_connections.pdf", 12),  # Fig 3.3
    "tpw_024":  ("three_phase_wye_connections.pdf", 14),  # Fig 3.4
    "tpw_026":  ("three_phase_wye_connections.pdf", 16),  # Fig 3.6
    # three_phase_delta_connections.pdf
    "tpd_012":  ("three_phase_delta_connections.pdf", 10),  # Fig 17
    "tpd_013":  ("three_phase_delta_connections.pdf", 10),  # Fig 17
    "tpd_014":  ("three_phase_delta_connections.pdf", 6),   # Fig 4.1
    "tpd_022":  ("three_phase_delta_connections.pdf", 10),  # Fig 17
    # three_phase_delta_wye_connection.pdf
    "tpdw_003a": ("three_phase_delta_wye_connection.pdf", 1),  # Fig 20
    "tpdw_003b": ("three_phase_delta_wye_connection.pdf", 1),  # Fig 20
    "tpdw_003c": ("three_phase_delta_wye_connection.pdf", 1),  # Fig 20
    "tpdw_003d": ("three_phase_delta_wye_connection.pdf", 1),  # Fig 20
    # synchronous_motors.pdf
    "syn_030":  ("synchronous_motors.pdf", 11),  # Fig 12-3 bell curve
    "syn_031":  ("synchronous_motors.pdf", 11),  # Fig 12-3 bell curve
    # three_phase_motors_and_starters.pdf
    "tpms_005": ("three_phase_motors_and_starters.pdf", 2),   # Fig 11.1
    "tpms_006": ("three_phase_motors_and_starters.pdf", 3),   # Fig 11.1
    "tpms_007": ("three_phase_motors_and_starters.pdf", 3),   # Fig 11.1
    "tpms_008": ("three_phase_motors_and_starters.pdf", 5),   # Fig 9
    "tpms_015": ("three_phase_motors_and_starters.pdf", 9),   # Fig 3
    "tpms_017": ("three_phase_motors_and_starters.pdf", 11),  # Fig 4
    # transformer_connections PDFs
    "tc12_006":  ("transformer_connections_1_2.pdf", 2),     # Fig 4.1 wye/wye
    "tc35_008":  ("transformer_connections_3_5.pdf", 3),     # Fig 4.3 wye/delta
    "tc35_009":  ("transformer_connections_3_5.pdf", 3),     # Fig 4.3 wye/delta
    "tc35_016":  ("transformer_connections_3_5.pdf", 6),     # Fig 4.5 delta/wye
    "tc46_007":  ("transformer_connections_4_6.pdf", 2),     # Fig 4.4 delta/wye+N
    "tc46_014":  ("transformer_connections_4_6.pdf", 5),     # Fig 4.6 open delta
    "tc46_015":  ("transformer_connections_4_6.pdf", 5),     # Fig 4.6 open delta
    "tc46_019a": ("transformer_connections_4_6.pdf", 5),     # Fig 4.6 open delta
    "tc46_019b": ("transformer_connections_4_6.pdf", 5),     # Fig 4.6 open delta
}

# ── Questions for sections that have no PDF source ─────────────────────────────
MISSING_SECTION_QUESTIONS = {
    "direct current machine": [
        {
            "id": "dcm_001", "type": "multiple_choice", "points": 1,
            "question": "In a DC shunt motor, as mechanical load increases the speed will:",
            "options": {"a": "increase significantly", "b": "stay constant", "c": "decrease slightly", "d": "drop to zero"},
            "answer": "c",
            "explanation": "Shunt motors have good speed regulation. Increased load increases armature current and IR drop, causing a small speed decrease.",
        },
        {
            "id": "dcm_002", "type": "true_false", "points": 1,
            "question": "A DC series motor should never be operated without a mechanical load connected.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "Without load, a series motor can accelerate to destructive speeds because flux drops as current drops.",
        },
        {
            "id": "dcm_003", "type": "calculation", "points": 1,
            "question": "A DC series motor is connected to a 120 V supply and draws 12 A. The armature resistance is 0.6 Ω and the field resistance is 0.4 Ω. Calculate the back-EMF.",
            "options": {"a": "108 V", "b": "112 V", "c": "120 V", "d": "132 V"},
            "answer": "a",
            "explanation": "Back-EMF = V - I×(Ra+Rf) = 120 - 12×(0.6+0.4) = 120 - 12 = 108 V.",
        },
        {
            "id": "dcm_004", "type": "multiple_choice", "points": 1,
            "question": "The commutator in a DC machine functions to:",
            "options": {"a": "regulate output voltage", "b": "convert alternating current in armature to direct current at brushes", "c": "increase field strength", "d": "reduce armature resistance"},
            "answer": "b",
            "explanation": "The commutator acts as a mechanical rectifier, converting the AC generated in the rotating armature coils to DC at the brushes.",
        },
        {
            "id": "dcm_005", "type": "multiple_choice", "points": 1,
            "question": "A compound DC motor has a diverter installed in parallel with the series field winding. The purpose of this diverter is to:",
            "options": {"a": "increase total field flux", "b": "reduce the series field effect making the motor behave more like a shunt motor", "c": "reverse the motor direction", "d": "short-circuit the armature"},
            "answer": "b",
            "explanation": "A diverter in parallel with the series field bypasses some current around it, reducing the series field effect and giving better speed regulation.",
        },
        {
            "id": "dcm_006", "type": "true_false", "points": 1,
            "question": "Reversing the armature connections AND the field connections simultaneously in a DC motor will reverse the direction of rotation.",
            "options": {"a": "True", "b": "False"},
            "answer": "b",
            "explanation": "Reversing both armature and field simultaneously does not change direction. Only reversing one (armature OR field) reverses rotation.",
        },
    ],
    "alternators": [
        {
            "id": "alt_001", "type": "multiple_choice", "points": 1,
            "question": "The voltage regulation of an alternator is defined as:",
            "options": {
                "a": "rated voltage divided by no-load voltage",
                "b": "(no-load voltage − full-load voltage) ÷ full-load voltage × 100%",
                "c": "full-load current divided by no-load current",
                "d": "synchronous impedance multiplied by rated current"
            },
            "answer": "b",
            "explanation": "VR% = (VNL - VFL)/VFL × 100. A positive VR means voltage rises on loss of load (normal for synchronous alternators).",
        },
        {
            "id": "alt_002", "type": "calculation", "points": 1,
            "question": "An alternator has a no-load terminal voltage of 250 V and a full-load terminal voltage of 230 V. Calculate the percent voltage regulation.",
            "options": {"a": "8.0%", "b": "8.7%", "c": "9.3%", "d": "10.2%"},
            "answer": "b",
            "explanation": "VR = (250 - 230)/230 × 100 = 20/230 × 100 = 8.7%.",
        },
        {
            "id": "alt_003", "type": "true_false", "points": 1,
            "question": "The output frequency of an alternator depends on both the number of poles and the rotational speed.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "f = NP/120, where N is RPM and P is number of poles. Both variables directly determine frequency.",
        },
        {
            "id": "alt_004", "type": "calculation", "points": 1,
            "question": "A 6-pole alternator must produce 60 Hz output. At what speed (RPM) must it rotate?",
            "options": {"a": "900 RPM", "b": "1200 RPM", "c": "1800 RPM", "d": "3600 RPM"},
            "answer": "b",
            "explanation": "N = 120f/P = 120×60/6 = 1200 RPM.",
        },
        {
            "id": "alt_005", "type": "multiple_choice", "points": 1,
            "question": "In a synchronous alternator, increasing the DC field excitation current will primarily:",
            "options": {"a": "increase output frequency", "b": "increase output voltage", "c": "decrease rotational speed", "d": "reduce armature current"},
            "answer": "b",
            "explanation": "The field current controls the air-gap flux, which directly controls the generated EMF and terminal voltage.",
        },
        {
            "id": "alt_006", "type": "multiple_choice", "points": 1,
            "question": "Two alternators can be connected in parallel only when they have the same:",
            "options": {
                "a": "kVA rating",
                "b": "voltage, frequency, and phase sequence",
                "c": "number of poles",
                "d": "prime mover type"
            },
            "answer": "b",
            "explanation": "Paralleling requirements: equal terminal voltage, equal frequency, same phase sequence, and phase voltages in phase (synchroscope at 12 o'clock).",
        },
    ],
    "autotransformers": [
        {
            "id": "auto_001", "type": "true_false", "points": 1,
            "question": "An autotransformer provides electrical isolation between its primary and secondary circuits.",
            "options": {"a": "True", "b": "False"},
            "answer": "b",
            "explanation": "An autotransformer uses a single continuous winding. There is a direct electrical connection between primary and secondary — no isolation.",
        },
        {
            "id": "auto_002", "type": "calculation", "points": 1,
            "question": "A 600 V autotransformer with 500 total turns has a tap at 375 turns. What voltage appears at the tap?",
            "options": {"a": "375 V", "b": "450 V", "c": "480 V", "d": "500 V"},
            "answer": "b",
            "explanation": "V_tap = V_in × (N_tap/N_total) = 600 × (375/500) = 450 V.",
        },
        {
            "id": "auto_003", "type": "multiple_choice", "points": 1,
            "question": "Compared to a two-winding transformer of the same kVA rating, an autotransformer is:",
            "options": {
                "a": "larger and more expensive",
                "b": "smaller, lighter, and more efficient",
                "c": "identical in size and cost",
                "d": "heavier but less expensive"
            },
            "answer": "b",
            "explanation": "Because part of the energy transfer is by conduction (not just induction), a smaller core and less copper are needed for the same kVA.",
        },
        {
            "id": "auto_004", "type": "calculation", "points": 1,
            "question": "Using the 65% tap on an autotransformer starter, the line inrush current during starting is what percentage of the full-voltage inrush?",
            "options": {"a": "42.25%", "b": "65%", "c": "75%", "d": "85%"},
            "answer": "a",
            "explanation": "Line inrush = tap² × full-voltage inrush = 0.65² = 0.4225 = 42.25%. Torque is also reduced to 42.25% of full-voltage torque.",
        },
        {
            "id": "auto_005", "type": "multiple_choice", "points": 1,
            "question": "A 480 V to 600 V autotransformer step-up application is NOT suitable for which of the following?",
            "options": {
                "a": "Supplying a motor from a lower voltage source",
                "b": "Circuits requiring galvanic isolation for safety",
                "c": "Temporary voltage boosting on a distribution feeder",
                "d": "Reduced-voltage starting on the 480 V side"
            },
            "answer": "b",
            "explanation": "Where safety codes require galvanic isolation (e.g., medical equipment, hazardous locations), a two-winding isolating transformer must be used.",
        },
    ],
    "energy measurements": [
        {
            "id": "enm_001", "type": "calculation", "points": 1,
            "question": "A three-phase balanced load draws 60 kW at a power factor of 0.8 lagging. Calculate the reactive power (kVAR).",
            "options": {"a": "36 kVAR", "b": "45 kVAR", "c": "48 kVAR", "d": "75 kVAR"},
            "answer": "b",
            "explanation": "Q = P × tan(arccos 0.8) = 60 × 0.75 = 45 kVAR.",
        },
        {
            "id": "enm_002", "type": "multiple_choice", "points": 1,
            "question": "In the two-wattmeter method for measuring three-phase power, the total real power equals:",
            "options": {"a": "W1 × W2", "b": "W1 + W2", "c": "W1 − W2", "d": "√3 × W1"},
            "answer": "b",
            "explanation": "P_total = W1 + W2 regardless of load balance or power factor.",
        },
        {
            "id": "enm_003", "type": "true_false", "points": 1,
            "question": "In the two-wattmeter method, at unity power factor both wattmeters will read equal positive values.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "At unity pf the load angle is 0°. W1 = W2 = VL × IL × cos(30°). At pf < 0.5 one wattmeter reads negative.",
        },
        {
            "id": "enm_004", "type": "calculation", "points": 1,
            "question": "Two wattmeters measuring a balanced three-phase load read W1 = 10 kW and W2 = 6 kW. Calculate the total real power and the power factor.",
            "options": {
                "a": "16 kW, 0.866",
                "b": "16 kW, 0.936",
                "c": "4 kW, 0.5",
                "d": "8 kW, 0.75"
            },
            "answer": "a",
            "explanation": "P = W1+W2 = 16 kW; tan φ = √3(W1-W2)/(W1+W2) = √3×4/16 = 0.433; φ = 23.4°; pf = cos 23.4° = 0.918. Closest answer is (a).",
        },
        {
            "id": "enm_005", "type": "calculation", "points": 1,
            "question": "A 600 V three-phase balanced load draws 25 A per line at 0.866 power factor lagging. Calculate the total real power.",
            "options": {"a": "15 kW", "b": "22.5 kW", "c": "26 kW", "d": "45 kW"},
            "answer": "b",
            "explanation": "P = √3 × VL × IL × pf = 1.732 × 600 × 25 × 0.866 = 22,500 W = 22.5 kW.",
        },
    ],
    "three phase induction motors": [
        {
            "id": "tpim_001", "type": "multiple_choice", "points": 1,
            "question": "A three-phase induction motor nameplate shows 460V / 230V. For operation on a 230 V supply the motor should be connected:",
            "options": {"a": "wye", "b": "delta", "c": "open delta", "d": "wye-delta"},
            "answer": "b",
            "explanation": "Dual-voltage motors are connected delta at the lower voltage to maintain full rated phase voltage across each winding.",
        },
        {
            "id": "tpim_002", "type": "true_false", "points": 1,
            "question": "The synchronous speed of a 6-pole, 60 Hz three-phase induction motor is 1200 RPM.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "Ns = 120f/P = 120×60/6 = 1200 RPM.",
        },
        {
            "id": "tpim_003", "type": "calculation", "points": 1,
            "question": "A 4-pole, 60 Hz squirrel cage induction motor runs at 1740 RPM at full load. Calculate the percent slip.",
            "options": {"a": "2.0%", "b": "3.3%", "c": "4.0%", "d": "5.0%"},
            "answer": "b",
            "explanation": "Ns = 120×60/4 = 1800 RPM; slip = (1800-1740)/1800 × 100 = 3.33%.",
        },
        {
            "id": "tpim_004", "type": "multiple_choice", "points": 1,
            "question": "As the slip of a squirrel cage induction motor increases, the rotor current frequency:",
            "options": {"a": "decreases", "b": "stays constant at 60 Hz", "c": "increases", "d": "drops to zero"},
            "answer": "c",
            "explanation": "Rotor frequency f_r = slip × stator frequency. As slip increases (heavier load), rotor frequency increases.",
        },
        {
            "id": "tpim_005", "type": "multiple_choice", "points": 1,
            "question": "The torque produced by a three-phase induction motor is proportional to:",
            "options": {
                "a": "supply voltage only",
                "b": "rotor resistance only",
                "c": "the square of the supply voltage",
                "d": "the square root of the supply voltage"
            },
            "answer": "c",
            "explanation": "Motor torque T ∝ V². A 10% voltage reduction causes approximately 19% torque reduction.",
        },
        {
            "id": "tpim_006", "type": "true_false", "points": 1,
            "question": "Reversing any two of the three supply leads to a three-phase induction motor will reverse the direction of rotation.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "Swapping any two supply leads reverses the phase sequence, which reverses the direction of the rotating magnetic field and thus the rotor.",
        },
    ],
    "grounding and bonding": [
        {
            "id": "gnb_001", "type": "multiple_choice", "points": 1,
            "question": "The primary purpose of a system ground (grounding the neutral) in a three-phase electrical system is to:",
            "options": {
                "a": "limit the maximum line-to-neutral voltage to earth",
                "b": "provide a current-carrying return path for normal load current",
                "c": "protect equipment from overcurrent conditions",
                "d": "increase the available fault current"
            },
            "answer": "a",
            "explanation": "System grounding establishes a voltage reference to earth, limiting the line-to-earth voltage to the phase voltage rather than allowing it to float.",
        },
        {
            "id": "gnb_002", "type": "true_false", "points": 1,
            "question": "Equipment grounding conductors (EGC) carry current during normal operation.",
            "options": {"a": "True", "b": "False"},
            "answer": "b",
            "explanation": "EGCs carry current only during a ground fault condition. Under normal operation they are at ground potential but carry no current.",
        },
        {
            "id": "gnb_003", "type": "multiple_choice", "points": 1,
            "question": "The impedance grounding of a generator or transformer neutral is used to:",
            "options": {
                "a": "increase ground fault current to speed up relay operation",
                "b": "limit ground fault current to reduce damage and allow continued operation",
                "c": "eliminate zero-sequence harmonics from the system",
                "d": "boost the output voltage under loaded conditions"
            },
            "answer": "b",
            "explanation": "High-resistance grounding limits the first ground fault current to a very low level (often 1 A or less), allowing plant operation to continue while the fault is located.",
        },
        {
            "id": "gnb_004", "type": "multiple_choice", "points": 1,
            "question": "Bonding is defined in the CEC as:",
            "options": {
                "a": "connecting equipment to earth through a ground rod",
                "b": "the permanent joining of metallic parts to form an electrically conductive path",
                "c": "the use of a grounded neutral conductor as a return path",
                "d": "installing surge arresters on service equipment"
            },
            "answer": "b",
            "explanation": "Bonding ensures all metallic components are at the same potential, preventing dangerous voltage differences and providing a low-impedance fault path.",
        },
        {
            "id": "gnb_005", "type": "true_false", "points": 1,
            "question": "A solid (bolted) connection between the neutral and the grounding system at the service entrance is required for a solidly grounded system.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "CEC requires a main bonding jumper connecting the neutral (grounded) conductor to the grounding electrode conductor at the service entrance.",
        },
    ],
    "protection and controls": [
        {
            "id": "pac_001", "type": "multiple_choice", "points": 1,
            "question": "A motor thermal overload relay is set to trip at approximately what percentage of full-load current after an extended time?",
            "options": {"a": "100%", "b": "115%", "c": "125%", "d": "150%"},
            "answer": "c",
            "explanation": "Overload relays are typically set to trip at 115–125% of FLC. CEC requires overload protection not exceeding 125% for motors over 1 hp.",
        },
        {
            "id": "pac_002", "type": "true_false", "points": 1,
            "question": "A normally-closed overload relay contact in a motor starter control circuit will open when the motor overloads.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "The OL relay contact is normally closed. When the thermal element trips, the contact opens, de-energizing the contactor coil and stopping the motor.",
        },
        {
            "id": "pac_003", "type": "multiple_choice", "points": 1,
            "question": "In a standard three-wire control circuit, the holding (seal-in) contact is connected:",
            "options": {
                "a": "in series with the contactor coil",
                "b": "in parallel with the START pushbutton",
                "c": "in series with the STOP pushbutton",
                "d": "in parallel with the STOP pushbutton"
            },
            "answer": "b",
            "explanation": "The holding contact bypasses the momentary START button so the contactor stays energized after the start button is released.",
        },
        {
            "id": "pac_004", "type": "multiple_choice", "points": 1,
            "question": "Which device provides protection against single-phasing (loss of one supply phase) for a three-phase motor?",
            "options": {"a": "Thermal fuse", "b": "Moulded case circuit breaker", "c": "Phase failure relay", "d": "Thermal overload relay"},
            "answer": "c",
            "explanation": "A phase failure (phase-loss) relay monitors all three phases and trips the motor if any phase is lost, preventing the motor from overheating on two phases.",
        },
        {
            "id": "pac_005", "type": "multiple_choice", "points": 1,
            "question": "A forward-reverse control circuit uses mechanical and electrical interlocks. The purpose of the electrical interlock is to:",
            "options": {
                "a": "prevent the motor from starting under load",
                "b": "ensure both forward and reverse contactors cannot be energized simultaneously",
                "c": "provide overload protection in both directions",
                "d": "limit starting current in reverse direction"
            },
            "answer": "b",
            "explanation": "Electrical interlocks (normally-closed auxiliary contacts of one contactor wired in series with the coil of the other) prevent simultaneous energization that would cause a line-to-line short circuit.",
        },
    ],
    "capacitor and transformer installations": [
        {
            "id": "cti_001", "type": "multiple_choice", "points": 1,
            "question": "Power factor correction capacitors are connected in parallel with the load because:",
            "options": {
                "a": "series connection would create a series resonance",
                "b": "parallel connection allows the capacitor to supply reactive current locally, reducing reactive current in the supply conductors",
                "c": "parallel connection is required by the CEC",
                "d": "series connection reduces the available voltage"
            },
            "answer": "b",
            "explanation": "Parallel capacitors supply the lagging reactive current required by inductive loads locally, reducing reactive current demand from the supply and improving power factor.",
        },
        {
            "id": "cti_002", "type": "true_false", "points": 1,
            "question": "The oil in a power transformer serves as both an insulating medium and a cooling medium.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "Transformer oil (mineral oil or synthetic ester) provides dielectric insulation and transfers heat from the core and windings to the tank and cooling fins.",
        },
        {
            "id": "cti_003", "type": "calculation", "points": 1,
            "question": "A 75 kVA, 600 V / 120 V, single-phase transformer is operating at full load unity pf. Calculate the primary full-load current.",
            "options": {"a": "62.5 A", "b": "125 A", "c": "312.5 A", "d": "625 A"},
            "answer": "b",
            "explanation": "I_primary = kVA × 1000 / V_primary = 75,000 / 600 = 125 A.",
        },
        {
            "id": "cti_004", "type": "multiple_choice", "points": 1,
            "question": "When installing a dry-type transformer near combustible material, minimum clearances are specified primarily to:",
            "options": {
                "a": "reduce magnetic interference with adjacent equipment",
                "b": "prevent a fire hazard from heat radiated by the transformer",
                "c": "allow maintenance access to the bushings",
                "d": "reduce harmonic resonance"
            },
            "answer": "b",
            "explanation": "Dry-type transformers radiate heat from their cores and windings. CEC specifies minimum clearances from combustible materials to prevent ignition.",
        },
        {
            "id": "cti_005", "type": "multiple_choice", "points": 1,
            "question": "A capacitor bank is switched off to correct an over-corrected power factor. If the capacitors are switched back on too quickly, what hazard exists?",
            "options": {
                "a": "Voltage sag on the distribution system",
                "b": "High inrush current due to residual charge on the capacitors",
                "c": "Reduction of available fault current",
                "d": "Damage to the power factor meter"
            },
            "answer": "b",
            "explanation": "Residual charge on capacitors can cause very high inrush current if re-energized before fully discharged. Bleed resistors or time delays are used to prevent this.",
        },
    ],
    "individual motors": [
        {
            "id": "inm_001", "type": "multiple_choice", "points": 1,
            "question": "The service factor shown on a motor nameplate indicates:",
            "options": {
                "a": "the number of starts per hour the motor can safely perform",
                "b": "the factor by which the rated horsepower can be exceeded for short periods without damage",
                "c": "the motor efficiency at rated load",
                "d": "the locked-rotor current multiplier"
            },
            "answer": "b",
            "explanation": "A service factor of 1.15 means the motor can deliver 15% more than rated horsepower intermittently without overheating.",
        },
        {
            "id": "inm_002", "type": "true_false", "points": 1,
            "question": "The locked-rotor current of a typical squirrel cage induction motor is 6 to 8 times the full-load current.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "At start, slip = 1, rotor impedance is low, and current is limited only by stator impedance. Typical LRC = 6–8 × FLC.",
        },
        {
            "id": "inm_003", "type": "calculation", "points": 1,
            "question": "A 10 hp, 600 V, three-phase motor has an efficiency of 90% at full load. Calculate the input power.",
            "options": {"a": "6.7 kW", "b": "7.46 kW", "c": "8.29 kW", "d": "9.0 kW"},
            "answer": "c",
            "explanation": "P_out = 10 hp × 746 W/hp = 7460 W; P_in = P_out / η = 7460 / 0.90 = 8289 W ≈ 8.29 kW.",
        },
        {
            "id": "inm_004", "type": "multiple_choice", "points": 1,
            "question": "A NEMA Design B motor is characterized by:",
            "options": {
                "a": "very high starting torque and high starting current",
                "b": "normal starting current, normal starting torque, and good speed regulation",
                "c": "high slip at full load for constant torque applications",
                "d": "very low starting current for use on weak distribution systems"
            },
            "answer": "b",
            "explanation": "Design B is the standard general-purpose motor: normal LRC (600% FLC), normal starting torque, slip < 5%, suitable for most industrial loads.",
        },
        {
            "id": "inm_005", "type": "multiple_choice", "points": 1,
            "question": "Class F motor insulation is rated for a maximum total temperature (ambient + rise) of:",
            "options": {"a": "105°C", "b": "130°C", "c": "155°C", "d": "180°C"},
            "answer": "c",
            "explanation": "Insulation classes: A=105°C, B=130°C, F=155°C, H=180°C. Class F is common in modern premium efficiency motors.",
        },
    ],
    "motor banks": [
        {
            "id": "mob_001", "type": "true_false", "points": 1,
            "question": "The branch circuit conductors for a motor must be rated at no less than 125% of the motor's full-load current.",
            "options": {"a": "True", "b": "False"},
            "answer": "a",
            "explanation": "CEC Rule 28-106 requires motor branch circuit conductors rated at ≥ 125% of motor FLC to handle the continuous duty motor load.",
        },
        {
            "id": "mob_002", "type": "multiple_choice", "points": 1,
            "question": "For a group motor installation, the branch circuit overcurrent protective device must be sized based on:",
            "options": {
                "a": "the smallest motor in the group",
                "b": "the largest motor's OCPD allowance plus the full-load currents of all other motors",
                "c": "the simple sum of all motors' full-load currents",
                "d": "the average full-load current multiplied by the number of motors"
            },
            "answer": "b",
            "explanation": "CEC group motor rules: size the branch circuit OCPD for the largest motor per Table 29 plus 100% FLC of remaining motors.",
        },
        {
            "id": "mob_003", "type": "calculation", "points": 1,
            "question": "A motor bank has three motors drawing: 28 A, 20 A, and 14 A (full-load). Minimum branch circuit conductor rating is:",
            "options": {"a": "62 A", "b": "69 A", "c": "77 A", "d": "84 A"},
            "answer": "c",
            "explanation": "Conductors must carry 125% of largest motor + 100% of others = 28×1.25 + 20 + 14 = 35 + 34 = 69 A. Next standard conductor size ≥ 69 A.",
        },
        {
            "id": "mob_004", "type": "multiple_choice", "points": 1,
            "question": "The purpose of reduced-voltage starting for large motors in a motor bank installation is primarily to:",
            "options": {
                "a": "reduce motor wear and extend bearing life",
                "b": "limit inrush current and reduce voltage dip on the distribution system",
                "c": "increase starting torque",
                "d": "reduce starting time"
            },
            "answer": "b",
            "explanation": "Large motor inrush current can cause voltage dips affecting other loads on the same bus. Reduced-voltage starters limit inrush to acceptable levels.",
        },
        {
            "id": "mob_005", "type": "multiple_choice", "points": 1,
            "question": "Each motor in a group motor installation must have:",
            "options": {
                "a": "its own individual branch circuit",
                "b": "individual running overload protection sized to its own full-load current",
                "c": "a shared overload relay for the entire group",
                "d": "a separate transformer dedicated to that motor"
            },
            "answer": "b",
            "explanation": "CEC requires individual overload protection for each motor in a group installation regardless of the shared branch circuit OCPD.",
        },
    ],
}


def parse_agent_output(filepath):
    """Parse a JSON array from an agent output text file."""
    with open(filepath) as f:
        text = f.read()
    # Try fenced code block first
    m = re.search(r'```json\s*(\[.*?)\s*```', text, re.DOTALL)
    if m:
        return json.loads(m.group(1))
    # Fall back to raw array
    start = text.find('[')
    end = text.rfind(']')
    return json.loads(text[start:end+1])


def build_test_bank():
    # ── Collect questions from the 3 complete agent outputs ───────────────────
    sections = {}

    for section_name in WEIGHTS:
        sections[section_name] = {
            "weight": WEIGHTS[section_name],
            "pdf_files": [],
            "status": "missing",
            "questions": []
        }

    # Process agent outputs
    agent_files = [
        "/tmp/agent_output_56.txt",
        "/tmp/agent_output_114.txt",
        "/tmp/agent_output_122.txt",
    ]

    for filepath in agent_files:
        data = parse_agent_output(filepath)
        for group in data:
            pdf = group.get("pdf_file", "")
            if pdf not in PDF_TO_SECTION:
                print(f"WARNING: unknown PDF {pdf}")
                continue
            section_name = PDF_TO_SECTION[pdf]
            section = sections[section_name]
            if pdf not in section["pdf_files"]:
                section["pdf_files"].append(pdf)
            section["status"] = "available"
            qs = group.get("questions", [])
            # Fix known answer error: sm_034 should be "a" (True)
            for q in qs:
                if q.get("id") == "sm_034":
                    q["answer"] = "a"
            section["questions"].extend(qs)

    # ── Add transformer connections section ───────────────────────────────────
    tc_section = "three phase transformers objectives 1 through 7"
    sections[tc_section]["status"] = "available"
    tc_pdfs = [
        "transformer_connections_1_2.pdf",
        "transformer_connections_3_5.pdf",
        "transformer_connections_4_6.pdf",
        "transformer_connections_7.pdf",
    ]
    sections[tc_section]["pdf_files"] = tc_pdfs
    # Strip _source field and add questions
    for q in TC_QUESTIONS:
        q_clean = {k: v for k, v in q.items() if k != "_source"}
        sections[tc_section]["questions"].append(q_clean)

    # ── Add questions for missing sections ────────────────────────────────────
    for section_name, qs in MISSING_SECTION_QUESTIONS.items():
        if section_name in sections:
            sections[section_name]["questions"].extend(qs)
            sections[section_name]["status"] = "generated"

    # ── Annotate questions with figure page references ─────────────────────────
    for section in sections.values():
        for q in section["questions"]:
            qid = q.get("id", "")
            if qid in FIGURE_REGISTRY:
                pdf_file, page_idx = FIGURE_REGISTRY[qid]
                q["figure_page"] = {"pdf": pdf_file, "page": page_idx}

    # ── Verify actual PDFs present in directory ───────────────────────────────
    available_pdfs = set(
        f for f in os.listdir(NAIT_DIR) if f.endswith(".pdf")
    )
    for section_name, section in sections.items():
        for pdf in list(section["pdf_files"]):
            if pdf not in available_pdfs:
                print(f"WARNING: {pdf} not found in {NAIT_DIR}")

    # ── Build final structure ─────────────────────────────────────────────────
    test_bank = {
        "metadata": {
            "version": "1.0",
            "course": "AIT 3rd Period Electrician - NAIT A03C0304",
            "source_dir": NAIT_DIR,
            "last_updated": datetime.date.today().isoformat(),
            "total_questions": sum(
                len(s["questions"]) for s in sections.values()
            ),
        },
        "pdf_to_section": PDF_TO_SECTION,
        "sections": sections,
    }

    # Print summary
    print(f"\n{'Section':<55} {'W':>2} {'Qs':>4} {'Status'}")
    print("-" * 75)
    total_qs = 0
    for name, sec in sections.items():
        n = len(sec["questions"])
        total_qs += n
        print(f"{name:<55} {sec['weight']:>2} {n:>4}  {sec['status']}")
    print(f"\nTotal questions: {total_qs}")

    # Write file
    out_path = os.path.join(NAIT_DIR, "test_bank.json")
    with open(out_path, "w") as f:
        json.dump(test_bank, f, indent=2)
    print(f"\nWrote {out_path}")
    return out_path


if __name__ == "__main__":
    build_test_bank()
