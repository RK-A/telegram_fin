# PRD.md — Telegram Finance Manager Bot (MVP)

## 1. Purpose

A Telegram bot that helps individual users track personal finances: log income and expenses, view balance, and analyse spending by category — all without leaving Telegram.

---

## 2. Goals & Non-Goals

**Goals (MVP)**
- Let users log transactions quickly via natural language or structured commands.
- Show up-to-date balance and spending summaries.
- Break down spending by category.
- Stay simple enough to ship and validate fast.

**Non-Goals (post-MVP)**
- Bank/open-banking integrations.
- Investment or tax tracking.
- Multi-user households or shared budgets.
- AI forecasting or automated insights.
- Web dashboard or mobile app.

---

## 3. User Stories

| # | As a user I want to… | So that… |
|---|----------------------|----------|
| U1 | Add an expense with a category and amount | My spending is recorded instantly |
| U2 | Add income | My balance stays accurate |
| U3 | See my current balance | I know how much I have left |
| U4 | See a spending summary for the current period | I understand where money goes |
| U5 | Browse spending by category | I can spot overspending |
| U6 | Set a monthly budget per category | I get warned before I overspend |
| U7 | Choose my currency | Amounts make sense to me |

---

## 4. Bot Commands (MVP)

| Command | Description |
|---------|-------------|
| `/start` | Onboarding: language, currency, first budget |
| `/add <amount> <category> [note]` | Log an expense |
| `/income <amount> [note]` | Log income |
| `/balance` | Show current balance |
| `/report [week\|month]` | Spending summary for the period |
| `/categories` | List available categories |
| `/budget [category] [limit]` | View or set a budget limit |
| `/help` | List all commands |

Natural-language fallback: if a message matches `"spent 50 on food"` or `"got paid 1000"`, parse and log automatically.

---

## 5. Functional Requirements

### 5.1 Transaction Logging
- Each transaction stores: `user_id`, `amount`, `type` (income/expense), `category`, `note` (optional), `created_at`, `currency`.
- Amounts are stored as integers in the smallest currency unit (cents/kopecks).
- Supported input: `/add 50 food coffee` or free text `"spent 50 on food"`.

### 5.2 Balance
- Balance = sum of all income − sum of all expenses for the user.
- Displayed with currency symbol.

### 5.3 Spending Summary
- Grouped by category.
- Filterable by `week` (Mon–Sun) or `month` (calendar month). Default: current month.
- Shows total spent, transaction count, and % of monthly budget (if set).

### 5.4 Budget Alerts
- When a category reaches **80 %** of its monthly limit → warning message.
- When a category reaches **100 %** → overspend notification.
- Alerts fire at the moment a transaction is logged (not on a schedule for MVP).

### 5.5 Multi-Currency
- User picks one base currency during onboarding.
- All amounts are stored and displayed in that currency.
- No FX conversion in MVP.

---

## 6. Default Categories

`Food`, `Transport`, `Housing`, `Health`, `Entertainment`, `Shopping`, `Education`, `Other`

Users cannot add custom categories in MVP (post-MVP feature).

---

## 7. Data Model (SQLite/PostgreSQL)

```sql
users (
  id            BIGINT PRIMARY KEY,   -- Telegram user_id
  currency      VARCHAR(3) NOT NULL DEFAULT 'EUR',
  created_at    TIMESTAMP NOT NULL DEFAULT now()
)

transactions (
  id            SERIAL PRIMARY KEY,
  user_id       BIGINT NOT NULL REFERENCES users(id),
  type          VARCHAR(7) NOT NULL,  -- 'income' | 'expense'
  amount_cents  INTEGER NOT NULL,     -- always positive
  category      VARCHAR(50),
  note          TEXT,
  created_at    TIMESTAMP NOT NULL DEFAULT now()
)

budgets (
  id            SERIAL PRIMARY KEY,
  user_id       BIGINT NOT NULL REFERENCES users(id),
  category      VARCHAR(50) NOT NULL,
  limit_cents   INTEGER NOT NULL,
  UNIQUE(user_id, category)
)
```

---

## 8. Non-Functional Requirements

| Concern | Requirement |
|---------|-------------|
| Response time | Bot replies within 2 s under normal load |
| Secrets | All tokens/DSNs via env vars; never hardcoded |
| Error handling | Friendly user messages; tracebacks only in logs |
| Event loop | No blocking calls in async handlers |
| Rate limits | Respect Telegram API limits; no send loops |
| Storage | SQLite for local/dev; PostgreSQL for production |

---

## 9. Out of Scope (MVP)

- Recurring transactions / scheduled entries
- Export to CSV / PDF
- Graphs / charts
- Reminders & scheduled reports
- Admin panel
- Localisation beyond English

---

## 10. Success Metrics (MVP)

| Metric | Target |
|--------|--------|
| Transactions logged per active user / week | ≥ 5 |
| Users who return after day 1 | ≥ 40 % |
| Average bot response time | < 2 s |
| Crash-free sessions | ≥ 99 % |

---

## 11. Milestones

| Phase | Scope |
|-------|-------|
| M1 — Core logging | `/add`, `/income`, `/balance`, DB schema |
| M2 — Reporting | `/report`, `/categories`, summary view |
| M3 — Budgets | `/budget`, 80 %/100 % alerts |
| M4 — Polish | Onboarding, natural language parsing, `/help` |