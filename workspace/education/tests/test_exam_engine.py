import json, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import generate_exam as ge
import score_exam as se

EDU = Path(__file__).parent.parent


def make_bank(tmp_path, sections=None):
    """Minimal valid bank directory."""
    bank = {
        "metadata": {"version": "1.0", "course": "Test"},
        "pdf_to_section": {},
        "sections": sections or {
            "topic a": {"weight": 2, "pdf_files": [], "status": "available",
                        "questions": [
                            {"id": "a_001", "type": "multiple_choice", "points": 1,
                             "question": "Pick a.",
                             "options": {"a": "right", "b": "w1", "c": "w2", "d": "w3"},
                             "answer": "a", "explanation": "a is right."},
                            {"id": "a_002", "type": "true_false", "points": 1,
                             "question": "True?",
                             "options": {"a": "True", "b": "False"},
                             "answer": "a", "explanation": "yes."},
                        ]},
            "topic b": {"weight": 2, "pdf_files": [], "status": "available",
                        "questions": [
                            {"id": "b_001", "type": "multiple_choice", "points": 1,
                             "question": "Pick b.",
                             "options": {"a": "w1", "b": "right", "c": "w2", "d": "w3"},
                             "answer": "b", "explanation": "b is right."},
                        ]},
        },
    }
    d = tmp_path / "bank"
    d.mkdir()
    (d / "test_bank.json").write_text(json.dumps(bank))
    return str(d)


def test_load_bank_takes_directory(tmp_path):
    bank_dir = make_bank(tmp_path)
    bank = ge.load_bank(bank_dir)
    assert "topic a" in bank["sections"]


def test_load_bank_real_period3_bank():
    bank = ge.load_bank(str(EDU / "3rd_period_electrical"))
    assert len(bank["sections"]) == 23


def test_write_manifest(tmp_path):
    qs = [
        {"id": "a_001", "_section": "topic a", "answer": "b"},
        {"id": "b_001", "_section": "topic b", "answer": "d"},
    ]
    out = tmp_path / "Exam_manifest.json"
    ge.write_manifest(qs, "red_seal", "Exam", str(out))
    m = json.loads(out.read_text())
    assert m["bank"] == "red_seal"
    assert m["questions"][0] == {"n": 1, "id": "a_001", "section": "topic a", "answer": "b"}
    assert m["questions"][1]["n"] == 2


def _manifest():
    return {"bank": "red_seal", "exam": "Drill 1", "date": "2026-07-11",
            "questions": [
                {"n": 1, "id": "a_001", "section": "topic a", "answer": "b"},
                {"n": 2, "id": "b_001", "section": "topic b", "answer": "d"},
            ]}


def test_score_marks_correct_and_wrong():
    rows = se.score(_manifest(), ["b", "a"])
    assert rows[0]["result"] == 1 and rows[0]["section"] == "topic a"
    assert rows[1]["result"] == 0 and rows[1]["given"] == "a"


def test_score_rejects_wrong_count():
    with pytest.raises(SystemExit):
        se.score(_manifest(), ["b"])


def test_append_rows_creates_csv_with_header(tmp_path):
    csv_path = tmp_path / "results" / "scores.csv"
    rows = se.score(_manifest(), ["b", "-"])
    se.append_rows(rows, str(csv_path))
    se.append_rows(rows, str(csv_path))  # append, not rewrite
    lines = csv_path.read_text().strip().split("\n")
    assert lines[0] == "date,bank,exam,qid,section,given,correct,result"
    assert len(lines) == 5
    assert "2026-07-11,red_seal,Drill 1,a_001,topic a,b,b,1" in lines[1]


def test_adaptive_weights_boosts_weak_and_unseen(tmp_path):
    csv_path = tmp_path / "scores.csv"
    csv_path.write_text(
        "date,bank,exam,qid,section,given,correct,result\n"
        "2026-07-11,tb,E1,a_001,topic a,a,a,1\n"
        "2026-07-11,tb,E1,a_002,topic a,a,a,1\n"
        "2026-07-11,tb,E1,b_001,topic b,a,b,0\n"
        "2026-07-11,other,E9,c_001,topic a,a,b,0\n"
    )
    sections = {"topic a": {"weight": 4}, "topic b": {"weight": 4},
                "topic c": {"weight": 4}}
    w = ge.adaptive_weights(sections, str(csv_path), "tb")
    assert w["topic a"] == 4.0          # 100% accuracy -> x1.0
    assert w["topic b"] == 8.0          # 0% accuracy -> x2.0
    assert w["topic c"] == 6.0          # unseen -> x1.5


def test_adaptive_weights_missing_csv_returns_base(tmp_path):
    sections = {"topic a": {"weight": 4}}
    w = ge.adaptive_weights(sections, str(tmp_path / "nope.csv"), "tb")
    assert w == {"topic a": 4.0}


def test_compute_distribution_accepts_float_weights():
    sections = {"a": {"weight": 4.0}, "b": {"weight": 8.0}}
    dist = ge.compute_distribution(sections, 9)
    assert sum(dist.values()) == 9 and dist["b"] > dist["a"]


def test_red_seal_bank_structure():
    bank = ge.load_bank(str(EDU / "red_seal"))
    secs = bank["sections"]
    assert len(secs) == 16
    periods = set()
    for name, sec in secs.items():
        assert sec["weight"] >= 1
        assert len(sec["questions"]) >= 5, f"{name} under-seeded"
        for q in sec["questions"]:
            assert q["answer"] in q["options"], f"{q['id']} answer not an option"
            assert q["explanation"], f"{q['id']} missing explanation"
            periods.add(q["period"])
    assert periods == {1, 2, 3, 4}


def test_network_plus_bank_structure():
    bank = ge.load_bank(str(EDU / "network_plus"))
    secs = bank["sections"]
    assert len(secs) == 5
    for name, sec in secs.items():
        assert len(sec["questions"]) >= 5
        for q in sec["questions"]:
            assert q["answer"] in q["options"]
            assert q["explanation"]


def test_security_plus_bank_structure():
    bank = ge.load_bank(str(EDU / "security_plus"))
    secs = bank["sections"]
    assert len(secs) == 5
    assert sum(s["weight"] for s in secs.values()) == 100
    for name, sec in secs.items():
        assert len(sec["questions"]) >= 5
        for q in sec["questions"]:
            assert q["answer"] in q["options"]
            assert q["explanation"]


# All question banks (Period 3 is PDF-extracted; the rest are authored).
BANKS = ["3rd_period_electrical", "red_seal", "network_plus", "security_plus",
         "cs50", "cs50p", "aws_developer", "lfcs", "aws_saa"]

# Guard against the "longest answer is correct" tell: someone who always picks
# the wordiest option should not beat chance (~25% on four options). We measure
# by word count (the visible "verbiage" cue) and allow headroom to 35% so a few
# naturally long correct answers don't fail the suite, while systematic drift
# (e.g. every correct answer a full sentence among fragments) trips it.
WORDIEST_TELL_CEILING = 0.35


def _wordiest_tell_rate(bank_dir):
    bank = ge.load_bank(str(EDU / bank_dir))
    total = flagged = 0
    for sec in bank["sections"].values():
        for q in sec["questions"]:
            opts = q.get("options")
            if not isinstance(opts, dict) or q.get("answer") not in opts:
                continue  # e.g. calculation-type questions without fixed options
            wl = {k: len(str(v).split()) for k, v in opts.items()}
            mx = max(wl.values())
            total += 1
            if wl[q["answer"]] == mx and list(wl.values()).count(mx) == 1:
                flagged += 1  # correct option is the uniquely wordiest
    return flagged, total


@pytest.mark.parametrize("bank_dir", BANKS)
def test_correct_answer_not_systematically_wordiest(bank_dir):
    flagged, total = _wordiest_tell_rate(bank_dir)
    rate = flagged / total
    assert rate <= WORDIEST_TELL_CEILING, (
        f"{bank_dir}: the correct answer is the uniquely wordiest option in "
        f"{flagged}/{total} = {rate:.0%} of questions (ceiling "
        f"{WORDIEST_TELL_CEILING:.0%}, chance ~25%). Rebalance option lengths: "
        f"trim over-explained answers and make distractors comparably specific."
    )


# New authored credential banks: bank id -> expected section count.
EXPECTED_SECTIONS = {
    "cs50": 7,
    "cs50p": 6,
    "aws_developer": 4,
    "lfcs": 6,
    "aws_saa": 4,
}


@pytest.mark.parametrize("bank_dir", list(EXPECTED_SECTIONS))
def test_new_credential_bank_structure(bank_dir):
    bank = ge.load_bank(str(EDU / bank_dir))
    secs = bank["sections"]
    assert len(secs) == EXPECTED_SECTIONS[bank_dir], f"{bank_dir} section count"
    for name, sec in secs.items():
        assert len(sec["questions"]) >= 5, f"{bank_dir}/{name} under-seeded"
        for q in sec["questions"]:
            assert q["type"] == "multiple_choice", f"{q['id']} not MC"
            assert q["answer"] in q["options"], f"{q['id']} answer not an option"
            assert q["explanation"], f"{q['id']} missing explanation"
