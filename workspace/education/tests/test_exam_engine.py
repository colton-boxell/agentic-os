import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import generate_exam as ge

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
