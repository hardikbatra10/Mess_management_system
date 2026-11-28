import React, { useEffect, useState } from "react";
import { PageLayout } from "./components/NavBars";

const ORDER = ["Breakfast", "Lunch", "Dinner"];
const fmt = (t) => (t ? t.slice(0, 5).padStart(5, "0") : "");

const Notifications = () => {
  const [timings, setTimings] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("http://localhost:5001/api/meal_timings")
      .then((res) => res.json())
      .then((data) => {
        if (!Array.isArray(data)) throw new Error(data?.error || "Bad response");
        setTimings(
          [...data].sort((a, b) => ORDER.indexOf(a.meal_type) - ORDER.indexOf(b.meal_type))
        );
      })
      .catch((err) => {
        console.error("Failed to fetch meal timings:", err);
        setError("Could not load notifications.");
      });
  }, []);

  return (
    <PageLayout title="Notifications">
      <div className="card">
        <h2>Today's meal reminders</h2>
        {error && <p className="error-message">{error}</p>}
        {!error && timings.length === 0 && <p>No notifications right now.</p>}
        <ul className="notification-list">
          {timings.map((t) => (
            <li key={t.meal_type}>
              <strong>{t.meal_type}</strong> is served {fmt(t.start_time)}–{fmt(t.end_time)}.
              Cancel at least 2 hours before {fmt(t.start_time)} to avoid a penalty.
            </li>
          ))}
        </ul>
      </div>
    </PageLayout>
  );
};

export default Notifications;
