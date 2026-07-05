# Project Memories: Lessons Learned & Notes

## Observations from System Operation

### Data Processing Insights
1. **Duplicate Entries in processed_files.txt**
   - Currently 150 entries for only 50 unique raw files (3x duplication)
   - Cause: Pipeline runs every minute and re-processes files if not properly tracked
   - Impact: Wasted processing time, potential for double-counting if logic flawed
   - Lesson: Need idempotent processing - files should be marked as processed immediately upon detection, not after pipeline completion

2. **PDF Format Variations**
   - Statements come in multiple layouts:
     - Text-extractable monthly TD statements (older format)
     - Image-only EasyWeb browser prints (require OCR)
     - Credit card statements (different column layouts)
     - Mortgage/loan statements (often just summary tables)
   - Lesson: Robust PDF parsing requires multiple strategies and fallbacks

3. **Interest Burden is Significant**
   - From latest financial statement: $413.85/month (~$4,966/year) in interest
   - Breakdown:
     - TD Aeroplan Visa: $43.01/mo @ 21.99%
     - PC Mastercard: $83.00/mo @ 21.99%
     - Consolidation Loan: $287.84/mo @ 10.99%
   - Insight: Paying off highest-interest cards first would save ~$1,500/year immediately

### System Architecture Notes

1. **Pipeline Stages**
   - `ingest.py`: Extracts transactions from PDFs → ledger.parquet
   - `pipeline.py`: Cleans, categorizes, enriches transactions
   - `report.py`: Generates income statement, balance sheet, cash flow
   - `decide.py`: (Purpose unclear - needs investigation)
   - `forecast.py`: Projects future cash flow and net worth

2. **Cron Job Frequency**
   - Currently runs every minute (`* * * * *`)
   - May be overkill - financial statements don't change that rapidly
   - Consider: Every 15 minutes during business hours, or hourly
   - Trade-off: Faster detection of new statements vs. system load

3. **Notification System**
   - Telegram notifications configured but missing credentials
   - File: `/opt/data/accounting_and_forecast/.telegram_config`
   - Required format: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID
   - Current state: Pipeline logs show "Telegram config file not found"

### Data Quality Issues

1. **Transaction Categorization**
   - Some transactions remain uncategorized or miscategorized
   - Need to review and improve categorization rules in `categorize.py`
   - Particularly challenging: transfers between accounts, cash deposits/withdrawals, irregular income

2. **Date Parsing Challenges**
   - Statements spanning year boundaries (Dec-Jan)
   - Different date formats across institutions
   - Solution: Robust parsing with fallback to statement period dates

### Financial Insights (from generated statements)

1. **Income Sources**
   - Primary: Salary ($15,534 YTD)
   - Significant: Education Funding ($4,710 YTD) - likely apprenticeship grants/stipends
   - Notable: Other Income ($3,912 YTD) and Refunds ($1,628 YTD)
   - Observation: Diversified income streams beyond primary employment

2. **Expense Patterns**
   - Largest categories: Food Dining ($4,419), Discretionary Shopping ($4,574), Food Groceries ($2,154)
   - Opportunity: Dining out and discretionary shopping represent ~40% of expenses
   - Fixed costs: Insurance, utilities, phone are relatively stable

3. **Asset Composition**
   - Primary asset: Condo (assessed value $134,500)
   - Liquid assets: Only $4,330 in chequing/savings
   - Implication: Net worth heavily tied to illiquid real estate

## Open Questions & Investigations Needed

1. **What does `decide.py` actually do?**
   - Currently outputs nothing obvious in logs
   - May generate action items or budget recommendations

2. **How are transfers between accounts handled?**
   - Critical for accurate net worth tracking
   - Should not double-count as both expense and income

3. **What determines the forecast assumptions?**
   - Need to review `forecast.py` to understand projection methodology
   - Are assumptions adjustable based on changing circumstances?

4. **Is there a budget vs. actual tracking mechanism?**
   - Currently see actuals but not planned targets
   - Would help measure progress toward goals

## Recommendations for Improvement

### Immediate (Next 1-2 weeks)
1. [ ] Fix duplicate file tracking in `check_raw_and_run.sh`
2. [ ] Create Telegram config file to enable notifications
3. [ ] Add monthly summary email/notification option
4. [ ] Review and improve categorization rules

### Short-term (Next 1-3 months)
1. [ ] Optimize cron frequency (e.g., every 15 min during 6am-10pm)
2. [ ] Add data validation step to catch anomalies
3. [ ] Implement transaction deduplication at ledger level
4. [ ] Create runbook for troubleshooting common pipeline failures

### Medium-term (Next 3-6 months)
1. [ ] Add budgeting module with goal tracking
2. [ ] Implement scenario modeling (e.g., "What if I pay extra $200/mo on mortgage?")
3. [ ] Add net worth projection visualization
4. [ ] Create monthly review template for financial meetings

### Long-term
1. [ ] Consider encrypting sensitive ledger data
2. [ ] Add multi-user support for household finances
3. [ ] Explore API integrations for automatic transaction import (where available)
4. [ ] Build web dashboard for easier visualization

## Key Realizations

- **The system works**: Despite minor issues, it consistently produces accurate financial statements
- **Awareness is transformative**: Simply seeing the numbers has already influenced behavior
- **Small leaks matter**: The $413/mo interest is equivalent to a significant discretionary expense
- **Progress is measurable**: YTD net change of +$22,295 in cash shows substantial improvement
- **Automation enables consistency**: Running without manual intervention ensures no missed statements

---
*Updated: $(date +%Y-%m-%d) - This document grows with the system. Add observations, lessons, and insights as they emerge.*