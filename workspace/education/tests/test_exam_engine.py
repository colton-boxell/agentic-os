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
