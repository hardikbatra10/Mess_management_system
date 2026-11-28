USE mess_management_system;

DROP PROCEDURE IF EXISTS CancelMealProcedure;
DROP PROCEDURE IF EXISTS AutoReserveMeals;
DROP PROCEDURE IF EXISTS UpdatePointsForMealAttendance;

DELIMITER //

-- Cancel today's meal of the given type for a user.
-- Allowed only if more than 2 hours remain before the meal starts.
-- Returns one row with either a `message` or an `error_message` column.
CREATE PROCEDURE CancelMealProcedure (
    IN p_user_id INT,
    IN p_meal_type VARCHAR(20)
)
BEGIN
    DECLARE v_meal_id INT DEFAULT NULL;
    DECLARE v_start_time TIME DEFAULT NULL;

    SELECT meal_id INTO v_meal_id
    FROM Meals
    WHERE meal_type = p_meal_type AND day_of_week = DAYNAME(CURDATE())
    LIMIT 1;

    IF v_meal_id IS NULL THEN
        SELECT 'Meal not found for the current day.' AS error_message;
    ELSE
        SELECT start_time INTO v_start_time
        FROM Meal_Timings
        WHERE meal_type = p_meal_type
        LIMIT 1;

        IF v_start_time IS NULL THEN
            SELECT 'Meal timing not found.' AS error_message;
        ELSEIF TIME_TO_SEC(TIMEDIFF(v_start_time, CURTIME())) <= 7200 THEN
            SELECT 'Cannot cancel meal less than 2 hours before the start time.' AS error_message;
        ELSE
            UPDATE Tickets
            SET status = 'Cancelled', purchase_date = CURRENT_TIMESTAMP
            WHERE user_id = p_user_id AND meal_id = v_meal_id;

            -- No ticket yet for this meal: record the cancellation anyway.
            IF ROW_COUNT() = 0 THEN
                INSERT INTO Tickets (user_id, meal_id, status)
                VALUES (p_user_id, v_meal_id, 'Cancelled');
            END IF;

            SELECT CONCAT(p_meal_type, ' meal cancelled successfully!') AS message;
        END IF;
    END IF;
END //

-- Reserve every one of today's meals for every user who has no ticket yet.
CREATE PROCEDURE AutoReserveMeals()
BEGIN
    INSERT INTO Tickets (user_id, meal_id, status)
    SELECT u.user_id, m.meal_id, 'Reserved'
    FROM Users u
    CROSS JOIN Meals m
    WHERE m.day_of_week = DAYNAME(CURDATE())
      AND NOT EXISTS (
          SELECT 1 FROM Tickets t
          WHERE t.user_id = u.user_id AND t.meal_id = m.meal_id
      );
END //

DELIMITER ;
