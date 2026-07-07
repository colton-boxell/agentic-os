# GOALS — system (health_report night watchman)

## Goal
Be the night watchman of the OS infrastructure: each night verify disk space,
vector-index freshness, trading-API connectivity, and API-key presence, confirm
the Telegram delivery path works, deliver a concise status report to the
operator, and route ESCALATE replies to Vera. Infrastructure only — not agent
diagnosis (Vera owns that).

## The automation loop is "done" when
The 02:00 nightly check runs unattended, verifies infra/connectivity/keys/
delivery, sends the operator a status report, and hands any escalation to Vera —
with no manual checking.
