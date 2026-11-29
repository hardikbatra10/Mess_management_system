-- Tickets are for a specific date (e.g. Lunch on 2026-12-05), not just a
-- weekly menu slot. Needed for cancelling future meals.
USE mess_management_system;

ALTER TABLE Tickets ADD COLUMN meal_date DATE NULL AFTER meal_id;

-- Existing sample tickets: assume they were for the day they were bought.
UPDATE Tickets SET meal_date = DATE(purchase_date) WHERE meal_date IS NULL;

ALTER TABLE Tickets MODIFY meal_date DATE NOT NULL;

-- One ticket per user, per meal, per date.
ALTER TABLE Tickets ADD UNIQUE KEY uniq_ticket (user_id, meal_id, meal_date);
