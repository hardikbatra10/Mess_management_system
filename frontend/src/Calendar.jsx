import React, { useMemo, useState } from "react";
import dayjs from "dayjs";
import "./Calendar.css";

const API = "http://localhost:5001/api";
const MEALS = ["Breakfast", "Lunch", "Dinner"];
const FMT = "YYYY-MM-DD"; // dates are kept as plain local-date strings (no timezone shifts)

const pretty = (ds) => dayjs(ds).format("ddd D MMM");

/**
 * Pick a day or a date range plus which meals, then cancel them all at once.
 * Props:
 *   userId        logged-in user's id
 *   cancellations [{meal_date: 'YYYY-MM-DD', meal_type}] upcoming cancelled meals
 *   onChange()    called after cancelling/restoring so the parent can reload
 */
const Calendar = ({ userId, cancellations = [], onChange }) => {
  const today = dayjs().startOf("day");
  const todayStr = today.format(FMT);

  const [month, setMonth] = useState(today.startOf("month"));
  const [fromDate, setFromDate] = useState(null);
  const [toDate, setToDate] = useState(null);
  const [meals, setMeals] = useState(MEALS);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null); // { type: 'ok' | 'error', text }

  // 'YYYY-MM-DD' -> ['Breakfast', ...] cancelled that day
  const cancelledByDate = useMemo(() => {
    const map = {};
    cancellations.forEach(({ meal_date, meal_type }) => {
      (map[meal_date] ||= []).push(meal_type);
    });
    return map;
  }, [cancellations]);

  const endDate = toDate || fromDate;
  const dayCount = fromDate ? dayjs(endDate).diff(dayjs(fromDate), "day") + 1 : 0;
  const mealCount = dayCount * meals.length;

  const handleDayClick = (ds) => {
    setNotice(null);
    if (!fromDate || toDate) {
      // start a new selection
      setFromDate(ds);
      setToDate(null);
    } else if (ds < fromDate) {
      setFromDate(ds);
    } else {
      setToDate(ds);
    }
  };

  const handleFromInput = (value) => {
    setNotice(null);
    if (!value) return setFromDate(null);
    setFromDate(value);
    if (toDate && toDate < value) setToDate(null);
  };

  const handleToInput = (value) => {
    setNotice(null);
    if (!value) return setToDate(null);
    if (!fromDate || value < fromDate) {
      setFromDate(value);
      setToDate(null);
    } else {
      setToDate(value);
    }
  };

  const toggleMeal = (meal) =>
    setMeals((prev) =>
      prev.includes(meal) ? prev.filter((m) => m !== meal) : MEALS.filter((m) => prev.includes(m) || m === meal)
    );

  const clearSelection = () => {
    setFromDate(null);
    setToDate(null);
  };

  const post = async (path, body) => {
    const res = await fetch(`${API}/${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "Request failed");
    return data;
  };

  const handleConfirm = async () => {
    if (!userId) return setNotice({ type: "error", text: "Please log in first." });
    if (!fromDate) return setNotice({ type: "error", text: "Pick a date on the calendar first." });
    if (meals.length === 0) return setNotice({ type: "error", text: "Choose at least one meal." });

    setBusy(true);
    try {
      const data = await post("cancel_meals", {
        user_id: userId,
        from_date: fromDate,
        to_date: endDate,
        meal_types: meals,
      });
      const errors = (data.results || []).filter((r) => r.result === "error");
      setNotice({
        type: errors.length ? "error" : "ok",
        text: data.message + (errors.length ? ` ${errors[0].message}` : ""),
      });
      clearSelection();
      onChange?.();
    } catch (err) {
      setNotice({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleUndo = async (meal_date, meal_type) => {
    setBusy(true);
    try {
      const data = await post("restore_meal", { user_id: userId, meal_type, meal_date });
      setNotice({ type: "ok", text: data.message });
      onChange?.();
    } catch (err) {
      setNotice({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  // ----- month grid -----
  const firstWeekday = month.day(); // 0 = Sunday
  const days = Array.from({ length: month.daysInMonth() }, (_, i) => month.date(i + 1));
  const canGoBack = month.isAfter(today.startOf("month"));

  return (
    <div className="calendar-container">
      <div className="tabs">Cancel upcoming meals</div>

      <div className="calendar">
        <div className="header">
          <button
            type="button"
            onClick={() => setMonth(month.subtract(1, "month"))}
            disabled={!canGoBack}
            aria-label="Previous month"
          >
            &lt;
          </button>
          <span>{month.format("MMMM YYYY")}</span>
          <button type="button" onClick={() => setMonth(month.add(1, "month"))} aria-label="Next month">
            &gt;
          </button>
        </div>

        <div className="weekdays">
          {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => (
            <div key={d}>{d}</div>
          ))}
        </div>

        <div className="days">
          {Array.from({ length: firstWeekday }, (_, i) => (
            <div className="empty" key={"e" + i}></div>
          ))}
          {days.map((d) => {
            const ds = d.format(FMT);
            const isPast = ds < todayStr;
            const isEdge = ds === fromDate || ds === toDate;
            const inRange = fromDate && ds >= fromDate && ds <= endDate;
            const cancelled = cancelledByDate[ds];
            const classes = [
              "day",
              isPast && "past",
              ds === todayStr && "today",
              inRange && "highlight",
              isEdge && "selected",
              cancelled && "has-cancel",
            ]
              .filter(Boolean)
              .join(" ");
            return (
              <button
                type="button"
                key={ds}
                className={classes}
                disabled={isPast}
                onClick={() => handleDayClick(ds)}
                title={cancelled ? `Cancelled: ${cancelled.join(", ")}` : undefined}
              >
                {d.date()}
              </button>
            );
          })}
        </div>
      </div>

      <div className="date-inputs">
        <label>
          From:
          <input type="date" min={todayStr} value={fromDate || ""} onChange={(e) => handleFromInput(e.target.value)} />
        </label>
        <label>
          To:
          <input
            type="date"
            min={fromDate || todayStr}
            value={toDate || ""}
            onChange={(e) => handleToInput(e.target.value)}
          />
        </label>
      </div>

      <div className="meal-checks">
        {MEALS.map((meal) => (
          <label key={meal}>
            <input type="checkbox" checked={meals.includes(meal)} onChange={() => toggleMeal(meal)} /> {meal}
          </label>
        ))}
      </div>

      <p className="selection-summary">
        {fromDate
          ? `${pretty(fromDate)}${endDate !== fromDate ? ` → ${pretty(endDate)}` : ""} · ${mealCount} meal${
              mealCount === 1 ? "" : "s"
            }`
          : "Click a date, or two dates for a range."}
      </p>

      <button type="button" className="confirm" onClick={handleConfirm} disabled={busy || !fromDate || !meals.length}>
        {busy ? "Working…" : "Cancel selected meals"}
      </button>

      {notice && <p className={`calendar-notice ${notice.type}`}>{notice.text}</p>}

      <div className="upcoming">
        <div className="upcoming-title">Your cancelled meals</div>
        {cancellations.length === 0 ? (
          <p className="upcoming-empty">None yet.</p>
        ) : (
          <ul>
            {cancellations.map(({ meal_date, meal_type }) => (
              <li key={meal_date + meal_type}>
                <span>
                  {pretty(meal_date)} · {meal_type}
                </span>
                <button type="button" className="undo" disabled={busy} onClick={() => handleUndo(meal_date, meal_type)}>
                  Undo
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};

export default Calendar;
