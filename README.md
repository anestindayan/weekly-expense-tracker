# Weekly Expense Tracker

A local web application built with Python, Flask, and SQLite to manage weekly budgets on a Monday–Sunday cycle, track daily routine expenses, monitor a separate standby pool, and visualize monthly savings.

## Features
- **Weekly Budget Cycle (Mon–Sun):** Automatically maps any calendar date to its Monday–Sunday week.
- **Dynamic Daily Safe Spend:** Calculates how much you can safely spend today based on your remaining weekly balance and days left.
- **Routine vs. Extra Tracking:** Separate inputs for daily routine expenses (Breakfast, Lunch, Dinner, Transport, Savings) and non-routine extra items.
- **Standby / Account Pool:** Track emergency or bank funds separately from weekly cash.
- **Monthly Summary & Charts:** Automatic monthly rollup with a Routine vs. Extra vs. Saved doughnut chart.

## Tech Stack
- **Backend:** Python, Flask, SQLite
- **Frontend:** HTML, CSS, Vanilla JavaScript, Chart.js

## Setup & Run Locally
1. Clone the repository:
   ```bash
   git clone [https://github.com/YOUR_USERNAME/weekly-expense-tracker.git](https://github.com/YOUR_USERNAME/weekly-expense-tracker.git)
   cd weekly-expense-tracker