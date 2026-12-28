let currentDate = new Date().toISOString().split("T")[0];
let currentWeekId = null;
let monthChart = null;

const fmt = (n) =>
  Number(n || 0).toLocaleString("en-LK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function showToast(msg = "Saved!") {
  const toast = document.getElementById("toast");
  toast.textContent = msg;
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 1500);
}

function shiftDate(dateStr, days) {
  const d = new Date(dateStr + "T00:00:00");
  d.setDate(d.getDate() + days);
  return d.toISOString().split("T")[0];
}

async function loadWeek(dateStr = currentDate) {
  currentDate = dateStr;
  const res = await fetch(`/api/week?date=${dateStr}`);
  const data = await res.json();
  renderWeek(data);

  const monthStr = data.week.start_date.slice(0, 7);
  document.getElementById("month-picker").value = monthStr;
  loadMonth(monthStr);
}

function renderWeek(data) {
  const { week, days, summary, standby } = data;
  currentWeekId = week.id;

  document.getElementById("date-picker").value = currentDate;
  document.getElementById("extra-date").value = currentDate;
  document.getElementById("standby-date").value = currentDate;
  document.getElementById("week-range-label").textContent =
    `Week: ${week.start_date} (Mon) to ${week.end_date} (Sun)`;

  // Summary cards
  document.getElementById("card-safe-today").textContent = `LKR ${fmt(summary.safe_spend_today)}`;
  document.getElementById("card-remaining-today").textContent =
    `Remaining today: LKR ${fmt(summary.remaining_today)} (${summary.days_left}d left)`;

  document.getElementById("card-withdrawal").textContent = `LKR ${fmt(summary.withdrawal)}`;
  document.getElementById("card-daily-target").textContent =
    `Base target: LKR ${fmt(summary.base_daily_target)} / day`;

  document.getElementById("card-spent").textContent = `LKR ${fmt(summary.total_spent)}`;
  document.getElementById("card-spent-split").textContent =
    `Routine: ${fmt(summary.total_routine)} | Extra: ${fmt(summary.total_extra_weekly)}`;

  document.getElementById("card-balance").textContent = `LKR ${fmt(summary.cash_balance)}`;
  document.getElementById("card-dedicated-savings").textContent =
    `Dedicated savings: LKR ${fmt(summary.total_dedicated_savings)}`;

  const eowEl = document.getElementById("card-eow-savings");
  eowEl.textContent = `LKR ${fmt(summary.end_of_week_savings)}`;
  eowEl.className = `card-value ${summary.end_of_week_savings >= 0 ? "positive" : "negative"}`;

  document.getElementById("card-standby").textContent = `LKR ${fmt(standby.balance)}`;

  // Settings bar
  document.getElementById("input-withdrawal").value = week.withdrawal_amount;
  document.getElementById("input-days-out").value = week.days_out;

  // Weekly table
  const tbody = document.getElementById("weekly-table-body");
  tbody.innerHTML = "";
  const allExtras = [];

  days.forEach((d) => {
    d.extras.forEach((e) => allExtras.push(e));
    const tr = document.createElement("tr");
    if (d.is_today) tr.classList.add("today-row");

    const savingClass =
      d.daily_saving === null ? "" : d.daily_saving >= 0 ? "positive" : "negative";
    const savingText = d.daily_saving === null ? "—" : fmt(d.daily_saving);

    tr.innerHTML = `
      <td><strong>${d.day_name.slice(0, 3)}</strong> <span class="hint">${d.short_date}</span></td>
      <td><input type="number" class="cell-input" data-field="breakfast" value="${d.breakfast || ""}" placeholder="0" /></td>
      <td><input type="number" class="cell-input" data-field="lunch" value="${d.lunch || ""}" placeholder="0" /></td>
      <td><input type="number" class="cell-input" data-field="dinner" value="${d.dinner || ""}" placeholder="0" /></td>
      <td><input type="number" class="cell-input" data-field="transport" value="${d.transport || ""}" placeholder="0" /></td>
      <td><input type="number" class="cell-input" data-field="savings" value="${d.savings || ""}" placeholder="0" /></td>
      <td>${fmt(d.routine_total)}</td>
      <td>${fmt(d.extra_weekly)}</td>
      <td><strong>${fmt(d.total_spent)}</strong></td>
      <td class="${savingClass}"><strong>${savingText}</strong></td>
    `;

    const inputs = tr.querySelectorAll(".cell-input");
    const saveRow = async () => {
      const payload = { date: d.date };
      inputs.forEach((inp) => (payload[inp.dataset.field] = parseFloat(inp.value) || 0));
      const res = await fetch("/api/daily", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        renderWeek(await res.json());
        loadMonth(document.getElementById("month-picker").value);
        showToast("Day saved!");
      }
    };

    inputs.forEach((inp) => {
      inp.addEventListener("change", saveRow);
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") inp.blur();
      });
    });

    tbody.appendChild(tr);
  });

  renderExtras(allExtras);
  renderStandby(standby.transactions);
}

function renderExtras(extras) {
  const list = document.getElementById("extra-list");
  if (!extras.length) {
    list.innerHTML = `<li class="hint">No extra expenses this week.</li>`;
    return;
  }
  list.innerHTML = extras
    .map(
      (e) => `
      <li>
        <div>
          <strong>${e.description}</strong>
          <span class="badge">${e.date}</span>
          <span class="badge">${e.paid_from}</span>
        </div>
        <div>
          <strong>LKR ${fmt(e.amount)}</strong>
          <button class="btn btn-danger" onclick="deleteExtra(${e.id})">&times;</button>
        </div>
      </li>`
    )
    .join("");
}

function renderStandby(txs) {
  const list = document.getElementById("standby-list");
  if (!txs.length) {
    list.innerHTML = `<li class="hint">No standby transactions yet.</li>`;
    return;
  }
  list.innerHTML = txs
    .map(
      (t) => `
      <li>
        <div>
          <strong>${t.description}</strong>
          <span class="badge">${t.date}</span>
        </div>
        <div>
          <strong class="${t.amount >= 0 ? "positive" : "negative"}">
            ${t.amount >= 0 ? "+" : ""}${fmt(t.amount)}
          </strong>
          <button class="btn btn-danger" onclick="deleteStandby(${t.id})">&times;</button>
        </div>
      </li>`
    )
    .join("");
}

async function deleteExtra(id) {
  const res = await fetch(`/api/extra/${id}`, { method: "DELETE" });
  if (res.ok) {
    renderWeek(await res.json());
    loadMonth(document.getElementById("month-picker").value);
    showToast("Removed extra expense");
  }
}

async function deleteStandby(id) {
  const res = await fetch(`/api/standby/${id}`, { method: "DELETE" });
  if (res.ok) {
    loadWeek(currentDate);
    showToast("Removed standby entry");
  }
}

async function loadMonth(monthStr) {
  const res = await fetch(`/api/month?month=${monthStr}`);
  const data = await res.json();
  const t = data.totals;

  document.getElementById("month-stats").innerHTML = `
    <span><strong>Withdrawn:</strong> LKR ${fmt(t.withdrawal)}</span>
    <span><strong>Spent:</strong> LKR ${fmt(t.total_spent)}</span>
    <span class="${t.total_saved >= 0 ? "positive" : "negative"}">
      <strong>Total Saved:</strong> LKR ${fmt(t.total_saved)}
    </span>
  `;

  const tbody = document.getElementById("month-table-body");
  tbody.innerHTML = data.weeks.length
    ? data.weeks
        .map(
          (w) => `
          <tr>
            <td>${w.start_date} &rarr; ${w.end_date}</td>
            <td>${fmt(w.withdrawal)}</td>
            <td>${fmt(w.routine)}</td>
            <td>${fmt(w.extra_weekly)}</td>
            <td>${fmt(w.total_spent)}</td>
            <td class="${w.saved >= 0 ? "positive" : "negative"}"><strong>${fmt(w.saved)}</strong></td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="6" class="hint" style="text-align:center;">No weeks recorded for this month.</td></tr>`;

  const ctx = document.getElementById("month-chart").getContext("2d");
  if (monthChart) monthChart.destroy();
  monthChart = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: ["Routine", "Extra (Weekly)", "Saved"],
      datasets: [
        {
          data: [t.routine, t.extra_weekly, Math.max(0, t.total_saved)],
          backgroundColor: ["#3b82f6", "#f59e0b", "#22c55e"],
          borderWidth: 0,
        },
      ],
    },
    options: {
      plugins: { legend: { labels: { color: "#f1f5f9" } } },
    },
  });
}

// Event Listeners
document.getElementById("prev-week-btn").addEventListener("click", () => loadWeek(shiftDate(currentDate, -7)));
document.getElementById("next-week-btn").addEventListener("click", () => loadWeek(shiftDate(currentDate, 7)));
document.getElementById("today-btn").addEventListener("click", () => loadWeek(new Date().toISOString().split("T")[0]));
document.getElementById("date-picker").addEventListener("change", (e) => loadWeek(e.target.value));
document.getElementById("month-picker").addEventListener("change", (e) => loadMonth(e.target.value));

document.getElementById("save-week-btn").addEventListener("click", async () => {
  const payload = {
    withdrawal_amount: parseFloat(document.getElementById("input-withdrawal").value) || 10000,
    days_out: parseInt(document.getElementById("input-days-out").value) || 7,
  };
  const res = await fetch(`/api/week/${currentWeekId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    renderWeek(await res.json());
    loadMonth(document.getElementById("month-picker").value);
    showToast("Week settings updated!");
  }
});

document.getElementById("extra-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    date: document.getElementById("extra-date").value,
    description: document.getElementById("extra-desc").value,
    amount: parseFloat(document.getElementById("extra-amount").value),
    paid_from: document.getElementById("extra-source").value,
  };
  const res = await fetch("/api/extra", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    document.getElementById("extra-desc").value = "";
    document.getElementById("extra-amount").value = "";
    renderWeek(await res.json());
    loadMonth(document.getElementById("month-picker").value);
    showToast("Extra expense added!");
  }
});

document.getElementById("standby-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    date: document.getElementById("standby-date").value,
    description: document.getElementById("standby-desc").value,
    amount: parseFloat(document.getElementById("standby-amount").value),
  };
  const res = await fetch("/api/standby", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    document.getElementById("standby-desc").value = "";
    document.getElementById("standby-amount").value = "";
    loadWeek(currentDate);
    showToast("Standby updated!");
  }
});

document.getElementById("clear-all-btn").addEventListener("click", async () => {
  const confirmed = confirm(
    "Are you sure you want to delete ALL expenses, weeks, and standby data? This cannot be undone."
  );
  if (!confirmed) return;

  const res = await fetch("/api/reset", { method: "POST" });
  if (res.ok) {
    loadWeek(new Date().toISOString().split("T")[0]);
    showToast("All data cleared!");
  }
});

// Initial load
loadWeek(currentDate);