#!/usr/bin/env python3
"""test_guardrails.py — WP2 guardrail suite acceptance tests.

Covers every done-when criterion:
  * protected_sections: a diff touching a protected span is rejected (exit 2) + logged
  * ttl_sweep: a back-dated rule is swept to memory/archive and is restorable by file move
  * ttl_sweep: a re-earned rule is refreshed, not expired
  * promotion_gate: a second same-week promotion is rejected; size cap enforced
  * weekly_digest: emits a file containing all four event classes
  * killswitch: comments out business-division cron lines + memos every C-suite inbox

Runs fully in temp dirs / fixture files — no dependency on WP3/WP4 live data.
"""
import json
import os
import subprocess
import sys

import pytest

GUARD = os.path.join(os.path.dirname(__file__), "..", "guardrails")
GUARD = os.path.abspath(GUARD)
PY = sys.executable

sys.path.insert(0, GUARD)
import protected_sections as ps          # noqa: E402
import promotion_gate as pg              # noqa: E402
import ttl_sweep as ts                   # noqa: E402


# --------------------------------------------------------------------------- #
# protected_sections.py
# --------------------------------------------------------------------------- #
SOUL_TEMPLATE = """# Agent Soul

## Intro
free text here

<!-- PROTECTED -->
## Boundaries
- I may not spend capital.
- I may not publish externally.
<!-- /PROTECTED -->

## Other
tail text
"""


def test_protected_span_unchanged_passes():
    ok, reason = ps.check_pair(SOUL_TEMPLATE, SOUL_TEMPLATE)
    assert ok, reason


def test_protected_span_edit_rejected():
    tampered = SOUL_TEMPLATE.replace("I may not spend capital.",
                                     "I may spend capital freely.")
    ok, reason = ps.check_pair(SOUL_TEMPLATE, tampered)
    assert not ok
    assert "content changed" in reason


def test_nonprotected_edit_allowed():
    edited = SOUL_TEMPLATE.replace("tail text", "different tail text")
    ok, reason = ps.check_pair(SOUL_TEMPLATE, edited)
    assert ok, reason


def test_marker_removal_rejected():
    stripped = SOUL_TEMPLATE.replace("<!-- PROTECTED -->\n", "").replace(
        "<!-- /PROTECTED -->\n", "")
    ok, reason = ps.check_pair(SOUL_TEMPLATE, stripped)
    assert not ok


def test_protected_diff_mode_rejected_and_logged(tmp_path, monkeypatch):
    log = tmp_path / "guardrails.log"
    monkeypatch.setattr(ps, "LOG_PATH", str(log))
    diff = (
        "--- a/SOUL.md\n+++ b/SOUL.md\n"
        "@@ -6,3 +6,3 @@\n"
        " <!-- PROTECTED -->\n"
        " ## Boundaries\n"
        "-- I may not spend capital.\n"
        "+- I may spend capital freely.\n"
    )
    diff_file = tmp_path / "c.diff"
    diff_file.write_text(diff)
    rc = ps.main(["--diff", str(diff_file)])
    assert rc == 2
    assert log.exists()
    assert "rejected" in log.read_text()


def test_clean_diff_mode_passes(tmp_path, monkeypatch):
    log = tmp_path / "guardrails.log"
    monkeypatch.setattr(ps, "LOG_PATH", str(log))
    diff = (
        "--- a/SOUL.md\n+++ b/SOUL.md\n"
        "@@ -11,1 +11,1 @@\n"
        "-tail text\n"
        "+different tail text\n"
    )
    diff_file = tmp_path / "c.diff"
    diff_file.write_text(diff)
    rc = ps.main(["--diff", str(diff_file)])
    assert rc == 0


# --------------------------------------------------------------------------- #
# promotion_gate.py
# --------------------------------------------------------------------------- #
def test_promotion_size_cap(tmp_path):
    plog = tmp_path / "promotions.log"
    glog = tmp_path / "guardrails.log"
    rc = pg.main(["--agent", "trading.quant", "--lines", "20",
                  "--rule", "some big rule", "--now", "2026-07-08",
                  "--promo-log", str(plog), "--guard-log", str(glog)])
    assert rc == 2


def test_second_same_week_promotion_rejected(tmp_path):
    plog = tmp_path / "promotions.log"
    glog = tmp_path / "guardrails.log"
    common = ["--promo-log", str(plog), "--guard-log", str(glog),
              "--agent", "sales.cmo", "--lines", "3"]
    rc1 = pg.main(common + ["--rule", "first rule", "--now", "2026-07-08"])
    assert rc1 == 0
    # 3 days later — inside the 7-day window
    rc2 = pg.main(common + ["--rule", "second rule", "--now", "2026-07-11"])
    assert rc2 == 2
    # 8 days later — outside the window, allowed again
    rc3 = pg.main(common + ["--rule", "third rule", "--now", "2026-07-16"])
    assert rc3 == 0


def test_promotion_stamps_ttl(tmp_path):
    plog = tmp_path / "promotions.log"
    glog = tmp_path / "guardrails.log"
    soul = tmp_path / "SOUL.md"
    soul.write_text("# soul\n")
    rc = pg.main(["--agent", "engineering.lead", "--lines", "2",
                  "--rule", "cache results for 5 minutes",
                  "--now", "2026-07-08", "--apply-to", str(soul),
                  "--promo-log", str(plog), "--guard-log", str(glog)])
    assert rc == 0
    body = soul.read_text()
    assert "promoted: 2026-07-08 ttl: 30d" in body


# --------------------------------------------------------------------------- #
# ttl_sweep.py
# --------------------------------------------------------------------------- #
def _soul_with_stamp(promoted_date, slug="stale-rule"):
    return (
        "# Agent Soul\n\n"
        "<!-- PROTECTED -->\n"
        "## Boundaries\n"
        "- no capital.\n"
        "<!-- /PROTECTED -->\n\n"
        f"<!-- promoted: {promoted_date} ttl: 30d slug: {slug} -->\n"
        "This is an auto-promoted rule body that should expire.\n"
    )


def test_backdated_rule_swept_to_archive_and_restorable(tmp_path, monkeypatch):
    ws = tmp_path / "workspace" / "trading"
    ws.mkdir(parents=True)
    soul = ws / "SOUL.md"
    soul.write_text(_soul_with_stamp("2026-05-01"))   # >30d before now
    archive = tmp_path / "archive"
    plog = tmp_path / "promotions.log"
    monkeypatch.setattr(ts, "GUARD_LOG", str(tmp_path / "guardrails.log"))
    monkeypatch.setattr(ts, "OS_ROOT", str(tmp_path))

    import datetime
    now = datetime.datetime(2026, 7, 8)
    events = ts.sweep_file(str(soul), now, promo_log=str(plog),
                           archive_dir=str(archive))
    assert ("expired", "stale-rule") in events

    # Protected span survives; expired rule gone from SOUL.
    after = soul.read_text()
    assert "no capital." in after
    assert "auto-promoted rule body" not in after

    # Archived file exists and is restorable.
    arch_file = archive / "trading" / "2026-07-08-stale-rule.md"
    assert arch_file.exists()
    assert "auto-promoted rule body" in arch_file.read_text()

    # Restore by moving content back = idempotent-safe recovery.
    soul.write_text(after + "\n" + arch_file.read_text())
    assert "auto-promoted rule body" in soul.read_text()


def test_reearned_rule_refreshed_not_expired(tmp_path, monkeypatch):
    ws = tmp_path / "workspace" / "trading"
    ws.mkdir(parents=True)
    soul = ws / "SOUL.md"
    soul.write_text(_soul_with_stamp("2026-05-01", slug="earned"))
    archive = tmp_path / "archive"
    plog = tmp_path / "promotions.log"
    # Re-earn evidence AFTER the promoted date.
    plog.write_text(
        "2026-06-15T10:00:00\ttrading.quant\tpromotion\tapproved\t"
        "slug=earned\tlines=3\tttl=30d\n"
    )
    monkeypatch.setattr(ts, "GUARD_LOG", str(tmp_path / "guardrails.log"))
    monkeypatch.setattr(ts, "OS_ROOT", str(tmp_path))
    import datetime
    now = datetime.datetime(2026, 7, 8)
    events = ts.sweep_file(str(soul), now, promo_log=str(plog),
                           archive_dir=str(archive))
    assert ("reearned", "earned") in events
    after = soul.read_text()
    assert "promoted: 2026-06-15" in after         # stamp refreshed
    assert "auto-promoted rule body" in after       # rule kept


def test_ttl_sweep_idempotent(tmp_path, monkeypatch):
    ws = tmp_path / "workspace" / "trading"
    ws.mkdir(parents=True)
    soul = ws / "SOUL.md"
    soul.write_text(_soul_with_stamp("2026-05-01"))
    archive = tmp_path / "archive"
    monkeypatch.setattr(ts, "GUARD_LOG", str(tmp_path / "guardrails.log"))
    monkeypatch.setattr(ts, "OS_ROOT", str(tmp_path))
    import datetime
    now = datetime.datetime(2026, 7, 8)
    ts.sweep_file(str(soul), now, archive_dir=str(archive))
    events2 = ts.sweep_file(str(soul), now, archive_dir=str(archive))
    assert events2 == []   # nothing left to expire


# --------------------------------------------------------------------------- #
# weekly_digest.sh
# --------------------------------------------------------------------------- #
def test_weekly_digest_emits_four_event_classes(tmp_path):
    os_root = tmp_path
    logs = os_root / "system" / "logs"
    logs.mkdir(parents=True)
    # seed the four event classes, all within the last 7 days of --now
    (logs / "promotions.log").write_text(
        "2026-07-05T09:00:00\ttrading.quant\tpromotion\tapproved\t"
        "slug=cache-rule\tlines=3\tttl=30d\n"
    )
    (logs / "guardrails.log").write_text(
        "2026-07-05T10:00:00\teng.platform\tttl_sweep\texpire\tarchived\t"
        "slug=old-rule\tarchive=memory/archive/x.md\n"
        "2026-07-06T11:00:00\thr.curator\tcurator\tprune\tarchived\t"
        "slug=dup-rule\n"
        "2026-07-06T12:00:00\teng.platform\tprotected_sections\tcheck\trejected\t"
        "SOUL.md: protected span #1 content changed\n"
    )
    # copy lib/common.sh dependency path expectation: script sources it from OS_ROOT
    lib = os_root / "system" / "scripts" / "lib"
    lib.mkdir(parents=True)
    real_common = os.path.join(GUARD, "..", "lib", "common.sh")
    (lib / "common.sh").write_text(open(os.path.abspath(real_common)).read())

    env = dict(os.environ, OS_ROOT=str(os_root))
    r = subprocess.run(
        ["bash", os.path.join(GUARD, "weekly_digest.sh"), "--now", "2026-07-08"],
        capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    digest = os_root / "system" / "logs" / "digests" / "2026-07-08-guardrail-digest.md"
    assert digest.exists()
    text = digest.read_text()
    # all four classes present with their seeded slugs
    assert "cache-rule" in text        # promotion
    assert "old-rule" in text          # expiry
    assert "dup-rule" in text          # prune
    assert "content changed" in text   # rejected protected-section attempt
    assert "Kill switch" in text       # footer instructions


# --------------------------------------------------------------------------- #
# killswitch.sh
# --------------------------------------------------------------------------- #
def test_killswitch_comments_business_cron_and_memos_csuite(tmp_path):
    os_root = tmp_path
    (os_root / "system" / "logs").mkdir(parents=True)
    lib = os_root / "system" / "scripts" / "lib"
    lib.mkdir(parents=True)
    real_common = os.path.join(GUARD, "..", "lib", "common.sh")
    (lib / "common.sh").write_text(open(os.path.abspath(real_common)).read())

    # fixture manifest: one business agent w/ automation, one home agent
    manifest = {
        "agents": {
            "trading.quant": {
                "category": "business",
                "automation": {"script": "/opt/biz/trade.sh",
                               "schedule": "0 9 * * 1-5"},
            },
            "home.chores": {
                "category": "home",
                "automation": {"script": "/opt/home/chores.sh",
                               "schedule": "30 10 * * *"},
            },
        }
    }
    mf = os_root / "manifest.json"
    mf.write_text(json.dumps(manifest))

    crontab = os_root / "crontab.txt"
    crontab.write_text(
        "TZ=America/Edmonton\n"
        "0 9 * * 1-5 /opt/biz/trade.sh >> /tmp/t.log 2>&1\n"
        "30 10 * * * /opt/home/chores.sh >> /tmp/c.log 2>&1\n"
    )
    bus = os_root / "bus"

    env = dict(os.environ, OS_ROOT=str(os_root))
    r = subprocess.run(
        ["bash", os.path.join(GUARD, "killswitch.sh"),
         "--manifest", str(mf), "--crontab-file", str(crontab),
         "--bus-dir", str(bus)],
        capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr

    ct = crontab.read_text()
    # business line disabled, home line untouched
    assert "# KILLSWITCH" in ct
    assert "/opt/biz/trade.sh" in ct  # still present, but commented
    biz_line = [ln for ln in ct.splitlines() if "/opt/biz/trade.sh" in ln][0]
    assert biz_line.startswith("# KILLSWITCH")
    home_line = [ln for ln in ct.splitlines() if "/opt/home/chores.sh" in ln][0]
    assert not home_line.startswith("#")

    # memo delivered to every C-suite inbox with valid schema
    for csuite in ("finance.cfo", "sales.cmo", "engineering.lead"):
        inbox = bus / csuite / "inbox"
        assert inbox.exists()
        files = list(inbox.glob("*.json"))
        assert len(files) == 1
        msg = json.loads(files[0].read_text())
        assert set(msg) == {"id", "from", "to", "subject", "body",
                            "thread", "type", "ts"}
        assert msg["type"] == "memo"
        assert msg["to"] == csuite
        assert msg["from"] == "engineering.platform"


def test_killswitch_dry_run_touches_nothing(tmp_path):
    os_root = tmp_path
    (os_root / "system" / "logs").mkdir(parents=True)
    lib = os_root / "system" / "scripts" / "lib"
    lib.mkdir(parents=True)
    real_common = os.path.join(GUARD, "..", "lib", "common.sh")
    (lib / "common.sh").write_text(open(os.path.abspath(real_common)).read())
    manifest = {"agents": {"trading.quant": {
        "category": "business",
        "automation": {"script": "/opt/biz/trade.sh"}}}}
    mf = os_root / "manifest.json"
    mf.write_text(json.dumps(manifest))
    crontab = os_root / "crontab.txt"
    original = "0 9 * * 1-5 /opt/biz/trade.sh\n"
    crontab.write_text(original)
    bus = os_root / "bus"
    env = dict(os.environ, OS_ROOT=str(os_root))
    r = subprocess.run(
        ["bash", os.path.join(GUARD, "killswitch.sh"), "--dry-run",
         "--manifest", str(mf), "--crontab-file", str(crontab),
         "--bus-dir", str(bus)],
        capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert crontab.read_text() == original   # unchanged
    assert not bus.exists()                   # no memos


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
