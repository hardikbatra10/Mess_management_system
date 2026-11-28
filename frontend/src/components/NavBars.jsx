import React from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { Home, User, Bell, Settings } from "lucide-react";
import Logo from "../assets/Logo.png";
import "../landingpage.css";
import { getStoredUser, homePathFor } from "./auth";

export const Sidebar = () => {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const home = homePathFor(getStoredUser());

  const items = [
    { path: home, icon: <Home />, label: "Home" },
    { path: "/Profile", icon: <User />, label: "Profile" },
    { path: "/Notifications", icon: <Bell />, label: "Notifications" },
    { path: "/Settings", icon: <Settings />, label: "Settings" },
  ];

  return (
    <div className="leftpart">
      <div className="sidebar">
        <div className="icons">
          <img className="IMG" alt="Logo" src={Logo} />
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              title={item.label}
              aria-label={item.label}
              className={`icon-button ${pathname === item.path ? "active" : ""}`}
              onClick={() => navigate(item.path)}
            >
              {item.icon}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};

export const TopNav = ({ title }) => {
  const navigate = useNavigate();
  return (
    <div className="toppart">
      <div className="navbar">
        <div className="navbar-left">{title}</div>
        <div className="navbar-right">
          <Bell
            className="nav-icon"
            aria-label="Notifications"
            onClick={() => navigate("/Notifications")}
          />
          <User
            className="nav-icon"
            aria-label="Profile"
            onClick={() => navigate("/Profile")}
          />
        </div>
      </div>
    </div>
  );
};

// Sidebar + top navbar wrapper for the simple pages.
export const PageLayout = ({ title, children }) => (
  <div className="page">
    <Sidebar />
    <div className="rightpart">
      <TopNav title={title} />
      <div className="bottompart">
        <div className="simple-page">{children}</div>
      </div>
    </div>
  </div>
);
