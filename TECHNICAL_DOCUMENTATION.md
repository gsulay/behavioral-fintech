# Behavioral FinTech - Technical Documentation

## Overview
**Behavioral FinTech** is a gamified personal finance web application built to encourage healthy financial habits. Rather than relying solely on traditional budgeting, the app integrates behavioral economics concepts—such as **Virtual Taxes**, **Spending Velocity**, and **Income Smoothing (ARIMA)**—to nudge users toward their financial goals.

The app follows the popular **50/30/20 Budget Rule** (50% Needs, 30% Wants, 20% Goals/Investments) and uses gamification (e.g., feeding a Virtual Pet via "Virtual Taxes") to make managing money engaging.

---

## Architecture Stack
The application uses a lightweight, modern stack suitable for an MVP development:
- **Backend**: Python 3, Flask framework
- **Database**: SQLite with SQLAlchemy ORM
- **Authentication**: Flask-Login
- **Frontend**: HTML5, Jinja2 templating, Tailwind CSS (via CDN), FontAwesome (Icons)
- **Testing**: Pytest

---

## Core Application Files

### 1. `app.py`
This is the heart of the backend, containing database models, application configuration, and all route definitions.

#### Data Models (`SQLAlchemy`)
- **`User`**: Stores user credentials, profile settings, estimated wage, and configurations for budgeting splits (e.g., target_wants=30).
- **`Transaction`**: Records all financial movements. Features tagging, categorization (Needs/Wants/Goals), and an `is_virtual_tax` flag to distinguish primary transactions from automated tax transfers.
- **`VirtualTaxGoal`**: Defines specific savings goals (e.g., "Vacation Fund"). When a user spends on a targeted category (like "Dining"), a secondary "virtual tax" transaction transfers a percentage of the spent amount toward this goal.

#### Key APIs & Logic
- **`dashboard_metrics()`**: Calculates real-time financial health, aggregating transactions by Needs, Wants, and Goals. It also calculates **Velocity**—the user's daily spending pace for "Wants"—to keep them mindful of their limit.
- **`handle_tax_goals()`**: Admin route to create or update Virtual Tax Goals.
- **`create_transaction()`**: API for logging new expenses. Crucially, it automatically triggers Virtual Tax contributions if the transaction category matches an active `VirtualTaxGoal`.
- **`predict_next_month_income()`**: Uses a basic Autoregressive Integrated Moving Average (ARIMA) logic (currently simplified) to estimate future income based on historical data, smoothing out variable income fluctuations.

### 2. `config.py`
Manages static configurations, primarily the category taxonomy used throughout the app.
- **`CATEGORIES`**: A structured dictionary that defines the buckets (Income, Needs, Wants, Goals/Investments).
- **Sub-tags & Colors**: Each category includes visual assets (Tailwind colors, FontAwesome icons) and default sub-tags (e.g., "Dining Out" -> "Coffee", "Takeout").
- **`is_human_capital`**: A behavioral flag to differentiate spending that invests in oneself (like Education or Fitness) from generic wants, allowing for exemptions from Virtual Taxes.

---

## Gamification & Behavioral Mechanics

The app distinguishes itself by embedding behavioral psychology into the core mechanics:

1. **Virtual Pet & Virtual Taxes**:
   - Instead of just saving money into an invisible account, "Virtual Taxes" gamify saving. A user can set a 10% tax on "Dining." If they spend $50 on dining, a $5 automated transaction is created to feed their "Virtual Pet" (representing their savings goal).
   - This concept lessens the friction of saving by making it an automatic, gamified consequence of discretionary spending.

2. **Daily Spending Velocity (`test_velocity.py` / `dashboard_metrics`)**:
   - Rather than just showing the total budget remaining, Velocity calculates a dynamic daily allowance based on the remaining days in the month and the 30% Wants budget. It helps users pace their daily spending in real-time.

3. **Timeframe Filtering & Isolation**:
   - Transactions and metrics can be toggled by "Week", "Month", or "All Time," helping users isolate recent financial behavior from past mistakes or successes.

---

## Frontend Structure

The user interface uses Tailwind CSS for responsive, mobile-first design. The templates reside in the `templates/` directory:

- **`base.html`**: The master layout. Contains the responsive sidebar (collapsible on desktop, bottom navigation bar on mobile) and global styling using Tailwind classes. Yields space for `{% block content %}`.
- **`index.html`**: The landing page for non-authenticated users, highlighting features and offering login/registration actions.
- **`dashboard.html`**: The main hub for logged-in users. Displays charts, metrics (Velocity, Budget breakdowns), and a form for adding new transactions.
- **`virtual_tax.html`**: The gamified interface specifically for managing Virtual Pet (Savings Goals). Users configure which spending categories are taxed and at what rate.
- **`profile.html`**: User settings. Allows modification of standard income, the 50/30/20 split rules, and enabling the ARIMA variable income functionality.
- **`login.html` & `register.html`**: Authentication forms.

---

## Testing Suite

Testing is implemented with Pytest to ensure the reliability of the logic. Tests reside alongside the app code:
- **`test_app.py`**: Tests the fundamental API routes, database creation, user creation, and time-based filtering of transactions.
- **`test_core.py`**: Focuses intensely on behavioral features. Ensures that Virtual Taxes correctly spawn secondary transactions, that profile updates correctly apply target splits, and that spending 'Velocity' calculates appropriately based on the user's allowance and current day of the month.

---

## Future Extensibility
Because the MVP is modular (SQLAlchemy models + isolated API endpoints), adding features like:
- **Plaid Integration** for automatic banking sync.
- **Custom Currency** formats.
- **Complex Pet Animations** on the front-end.
can be implemented directly without significantly refactoring the core financial engine in `app.py`.

