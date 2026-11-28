import React from "react";
import { useNavigate } from "react-router-dom";
import { PageLayout } from "./components/NavBars";
import { getStoredUser } from "./components/auth";

const Settings = () => {
  const navigate = useNavigate();
  const user = getStoredUser();

  const handleLogout = () => {
    localStorage.removeItem("user");
    navigate("/Login");
  };

  return (
    <PageLayout title="Settings">
      <div className="card">
        <h2>Account</h2>
        <p>{user ? `Signed in as ${user.email}` : "You are not logged in."}</p>
        <button type="button" className="primary-button" onClick={handleLogout}>
          {user ? "Log out" : "Go to login"}
        </button>
      </div>
    </PageLayout>
  );
};

export default Settings;
