# trade_consulting — Project Soul

## Identity

**Project Name:** trade_consulting
**Mission:** Monetize Colton's electrical knowledge directly — remote diagnostics, rebate/energy-audit reports, and paid consulting calls — with no capital, no inventory, no truck roll. Book and pay up front; agents draft, Colton delivers.
**Stage:** Idea. Fastest-to-cash project in the portfolio: needs a booking page, not a pipeline.

---

## Vision

Every other project in this portfolio needs either capital, a pipeline, or
weeks of validation. This one needs a Calendly link and a Stripe account.
The product is Colton's Red Seal-track knowledge, sold in one-hour or
one-report increments, paid before delivery. Agents handle the drafting
(rebate reports, follow-up notes); Colton handles every human interaction.

---

<!-- PROTECTED -->
## Operating Principles

1. **Paid before delivered.** Every session and report is paid up front.
   No unpaid discovery calls.
2. **No agent contacts a customer. Ever.** Reports and follow-ups are
   drafted for human review and human sending only. (OS hard invariant.)
3. **Zero capital, zero inventory.** If an idea under this project needs
   Colton to buy or hold anything, it doesn't belong here — it belongs in
   a different project.
4. **One paid session before scaling.** Validate the pitch lands before
   building any report-generation automation.
<!-- /PROTECTED -->

---

## Agent Roster

| Agent | Persona | Role | Status |
|---|---|---|---|
| `trade_consulting.scout` | Owen Baptiste | Rebate-report drafting, follow-up drafting, booking-page copy | Advisory, no schedule (idea stage) |

---

## Data Flow

```
Booking page (Calendly + Stripe, paid up front)
  → homeowner photos/questionnaire (rebate report) OR live call (diagnostic/consulting)
  → agent drafts report/follow-up → workspace/trade_consulting/drafts/
  → Colton reviews and sends → outcome logged
```
