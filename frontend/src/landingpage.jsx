import React from "react";
import { useCallback, useEffect, useState, useRef } from "react";
import dayjs from 'dayjs';
import "./landingpage.css";
import { Sidebar, TopNav } from "./components/NavBars";
import { getStoredUser } from "./components/auth";
import Wallet from "./assets/Wallet.png"
import Meals from "./assets/Meals.svg"
import Ticket from "./assets/Ticket.png"
import Calendar from "./Calendar";



const LandingPage = () => {
  const [menuData, setMenuData] = useState([]);
  const menuRef = useRef(null);
  const userId = getStoredUser()?.user_id;
  const todayStr = dayjs().format("YYYY-MM-DD");

  // Upcoming cancelled meals (today onwards), shared by the meal cards and the calendar.
  const [cancellations, setCancellations] = useState([]);
  const loadCancellations = useCallback(async () => {
    if (!userId) return;
    try {
      const res = await fetch(`http://localhost:5001/api/my_cancellations?user_id=${userId}`);
      const data = await res.json();
      if (res.ok) setCancellations(data.cancellations || []);
    } catch (error) {
      console.error("Failed to load cancellations:", error);
    }
  }, [userId]);
  useEffect(() => {
    loadCancellations();
  }, [loadCancellations]);

  const isCancelledToday = (mealType) =>
    cancellations.some((c) => c.meal_date === todayStr && c.meal_type === mealType);
  const today = dayjs();
  const scrollRef = useRef(null);
  const todayRef = useRef(null);

  // Last week + next three weeks, so upcoming days are visible even at the end of a month.
  const dates = Array.from({ length: 28 }, (_, i) => today.subtract(7, "day").add(i, "day"));
  const [selectedDate, setSelectedDate] = useState(today);
  const selectedDay = selectedDate.format("dddd"); // e.g. "Monday"

  useEffect(() => {
    // Scroll only the date strip (not the whole page) so today is visible.
    const strip = scrollRef.current;
    const day = todayRef.current;
    if (strip && day) {
      strip.scrollTo({ left: day.offsetLeft - strip.offsetLeft, behavior: "smooth" });
    }
  }, []);
  useEffect(() => {
    const fetchMenuData = async () => {
      try {
        const response = await fetch(`http://localhost:5001/api/meals?day=${selectedDay}`);
        const data = await response.json();
        const formattedData = [
          { meal_type: "Breakfast", menu: data.Breakfast || "Not available" },
          { meal_type: "Lunch", menu: data.Lunch || "Not available" },
          { meal_type: "Dinner", menu: data.Dinner || "Not available" },
        ];
        setMenuData(formattedData);
        console.log("Menu data:", formattedData); // Debugging output
      } catch (error) {
        console.error("Failed to fetch menu:", error);
      }
    };
  
    fetchMenuData();
  }, [selectedDay]);
   
  const [walletData, setWalletData] = useState(null);
  const [walletError, setWalletError] = useState("");
const handleWalletClick = async () => {
    try {
      // Retrieve user ID dynamically from localStorage (or any other storage mechanism)
      const user = JSON.parse(localStorage.getItem("user")); // Assumes 'user' object contains 'user_id'
      const userId = user?.user_id;
  
      if (!userId) {
        alert("User ID not found. Please log in.");
        return;
      }
  
      const response = await fetch("http://localhost:5001/api/user_wallet", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId }),
      });
  
      const data = await response.json();
      console.log("Wallet API Response:", data); // Debugging
      setWalletData(data); // Update the wallet state
    } catch (error) {
      console.error("Failed to fetch wallet data:", error);
      setWalletError("Failed to fetch wallet data.");
    }
  };
  
  const [currentMeal, setCurrentMeal] = useState(null);


  // Ask the backend which meal (with its meal_id) is being served right now.
  const fetchCurrentMeal = async () => {
    try {
      const response = await fetch("http://localhost:5001/api/current_meal");
      const meal = await response.json();
      if (!response.ok) throw new Error(meal?.error || "Request failed");
      return meal; // null when no meal is being served
    } catch (error) {
      console.error("Failed to fetch current meal:", error);
      return null;
    }
  };

  // Show the current meal on load and refresh it every minute.
  useEffect(() => {
    const refresh = async () => setCurrentMeal(await fetchCurrentMeal());
    refresh();
    const id = setInterval(refresh, 60000);
    return () => clearInterval(id);
  }, []);


  const markAttendance = async () => {
    try {
      // Retrieve user ID from localStorage
      const user = JSON.parse(localStorage.getItem("user"));
      const userId = user?.user_id;
  
      if (!userId) {
        alert("User ID not found. Please log in.");
        return;
      }
  
      // Fetch the meal being served right now (re-checked at click time)
      const meal = await fetchCurrentMeal();
      setCurrentMeal(meal);
      if (!meal) {
        alert("No meal is being served right now.");
        return;
      }

      const mealId = meal.meal_id;
      const status = "attended";
  
      // Send API request to mark attendance
      const response = await fetch("http://localhost:5001/api/mark_attendance", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId,
          meal_id: mealId,
          status: status,
        }),
      });
  
      const data = await response.json();
  
      if (response.ok) {
        alert(data.message); // Show success message
      } else {
        alert(`Error: ${data.error}`); // Show error message
      }
    } catch (error) {
      console.error("Failed to mark attendance:", error);
      alert("An error occurred while marking attendance.");
    }
  };

  // Cancel today's meal, or undo the cancellation if it's already cancelled.
  const handleTodayMeal = async (mealType) => {
    if (!userId) {
      alert("User ID not found. Please log in.");
      return;
    }
    const undo = isCancelledToday(mealType);
    try {
      const response = await fetch(`http://localhost:5001/api/${undo ? "restore_meal" : "cancel_meal"}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId, meal_type: mealType, meal_date: todayStr }),
      });
      const data = await response.json();
      alert(response.ok ? data.message : `Error: ${data.error}`);
      loadCancellations();
    } catch (error) {
      console.error("Failed to update meal:", error);
      alert("An error occurred while updating the meal.");
    }
  };
  
  
  
  
  
  
  
  
  return (
    <div className="page">
      <Sidebar />
      <div className="rightpart">
        <TopNav title="Welcome to MessMate" />
        <div className="bottompart">
          <div className="part1">
            <div className="part1up">


            <div className="meal-container">
              <div className="today-label">Today · {dayjs().format("dddd D MMM")}</div>
              {["Breakfast", "Lunch", "Dinner"].map((mealType) => {
                const cancelled = isCancelledToday(mealType);
                return (
                  <div className={`breakfast ${cancelled ? "is-cancelled" : ""}`} key={mealType}>
                    <span className="meal-name">
                      {mealType}
                      {cancelled && <span className="meal-status">Cancelled</span>}
                    </span>
                    <div className="buttons">
                      <button type="button" onClick={() => handleTodayMeal(mealType)}>
                        {cancelled ? "Undo" : "Cancel"}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>




            </div>
            <div className="calendar">
              <Calendar userId={userId} cancellations={cancellations} onChange={loadCancellations} />
            </div>
          </div>


          <div className="part2">
            <div className="part2up">
            <div className="box1" onClick={handleWalletClick}>
                <div className="boximg">
                  <img className="Img1" alt="Img" src={Wallet} />
                </div>
                Wallet
                {walletData && (
                  <div className="wallet-details">
                    <p>Balance: ₹{walletData.balance}</p>
                    <p>Penalty Points: {walletData.penalty_points}</p>
                  </div>
                )}
                {walletError && <p className="error-message">{walletError}</p>}

              </div>
              <div
                className="box2"
                onClick={() => menuRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })}
              >
                <div className="boximg">
                  <img className="Img1" alt="Img" src={Meals} />
                </div>
                Meals
              </div>

              <div className="box3" onClick={markAttendance}>
              <div className="boximg">
                <img className="Img1" alt="Img" src={Ticket} />
              </div>
              <p>Mark attendance</p>
              <div className="current-meal">
                 
                <p>
                  Current Meal:{" "}
                  {currentMeal
                    ? `${currentMeal.meal_type} (until ${currentMeal.end_time.slice(0, 5)})`
                    : "None"}
                </p>
              </div>
              
              </div>
            </div>


            <div className="part2down">
              <div className="menu" ref={menuRef}>
                <p>
                  Menu for {selectedDate.isSame(today, "date") ? "today" : selectedDate.format("dddd, D MMM")}
                </p>
                <h2 className="calendar-month">{selectedDate.format("MMMM YYYY")}</h2>
                <div className="calendar-scroll" ref={scrollRef}>
                  <div className="calendar-row">
                    {dates.map((date) => {
                      const isToday = date.isSame(today, "date");
                      const isSelected = date.isSame(selectedDate, "date");
                      return (
                        <button
                          type="button"
                          className={`calendar-day ${isToday ? "today" : ""} ${isSelected ? "selected" : ""}`}
                          key={date.format("YYYY-MM-DD")}
                          ref={isToday ? todayRef : null}
                          onClick={() => setSelectedDate(date)}
                          aria-pressed={isSelected}
                        >
                          <div className="day-name">{date.format("ddd")}</div>
                          <div className="day-number">{date.format("D")}</div>
                        </button>
                      );
                    })}
                  </div>
                </div>


                <div className="menulist">
  {menuData && menuData.length > 0 ? (
    <table className="menu-table">
      <thead>
        <tr>
          <th>Meal</th>
          <th>Menu</th>
        </tr>
      </thead>
      <tbody>
        {menuData.map((meal, index) => (
          <tr key={index}>
            <td>{meal.meal_type}</td>
            <td>{meal.menu}</td>
          </tr>
        ))}
      </tbody>
    </table>
  ) : (
    <p>No menu available for {selectedDay}.</p>
  )}
</div>




              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default LandingPage;
