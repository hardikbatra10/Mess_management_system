// Logged-in user helpers (user is stored in localStorage by Login.jsx).
export const getStoredUser = () => {
  try {
    return JSON.parse(localStorage.getItem("user"));
  } catch {
    return null;
  }
};

export const homePathFor = (user) =>
  user?.role === "Staff" ? "/AdminPage" : "/LandingPage";
