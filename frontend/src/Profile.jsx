import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PageLayout } from "./components/NavBars";
import { getStoredUser } from "./components/auth";

const Profile = () => {
  const user = getStoredUser();
  const [wallet, setWallet] = useState(null);

  useEffect(() => {
    if (!user?.user_id || user.role !== "Student") return;
    fetch("http://localhost:5001/api/user_wallet", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: user.user_id }),
    })
      .then((res) => res.json())
      .then(setWallet)
      .catch((err) => console.error("Failed to fetch wallet:", err));
  }, [user?.user_id, user?.role]);

  if (!user) {
    return (
      <PageLayout title="Profile">
        <div className="card">
          <p>You are not logged in.</p>
          <Link to="/Login">Go to login</Link>
        </div>
      </PageLayout>
    );
  }

  const rows = [
    ["Name", user.full_name],
    ["Email", user.email],
    ["Roll No.", user.roll_no],
    ["Phone", user.phone_number],
    ["Role", user.role],
    ["Hostel", user.hostel],
  ];

  return (
    <PageLayout title="Profile">
      <div className="card">
        <h2>{user.full_name}</h2>
        <table className="menu-table">
          <tbody>
            {rows.map(([label, value]) => (
              <tr key={label}>
                <th>{label}</th>
                <td>{value ?? "—"}</td>
              </tr>
            ))}
            {wallet && (
              <>
                <tr>
                  <th>Points balance</th>
                  <td>{wallet.balance}</td>
                </tr>
                <tr>
                  <th>Penalty points</th>
                  <td>{wallet.penalty_points}</td>
                </tr>
              </>
            )}
          </tbody>
        </table>
      </div>
    </PageLayout>
  );
};

export default Profile;
