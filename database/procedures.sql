USE mess_management_system;

DROP PROCEDURE IF EXISTS CancelMealProcedure;
DROP PROCEDURE IF EXISTS AutoReserveMeals;
DROP PROCEDURE IF EXISTS UpdatePointsForMealAttendance;

DELIMITER //

-- Cancel one meal (type + date) for a user.
--   p_meal_date      : the date of the meal (NULL = today). Past dates are refused.
--   p_cutoff_minutes : how long before the meal starts cancelling closes
--                      (120 = the normal 2-hour rule, 0 = allowed any time).
-- Returns one row: result ('cancelled' | 'already' | 'error') and message.
CREATE PROCEDURE CancelMealProcedure (
    IN p_user_id INT,
    IN p_meal_type VARCHAR(20),
    IN p_meal_date DATE,
    IN p_cutoff_minutes INT
)
BEGIN
    DECLARE v_meal_id INT DEFAULT NULL;
    DECLARE v_start_time TIME DEFAULT NULL;
    DECLARE v_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_label VARCHAR(60);

    IF p_meal_date IS NULL THEN
        SET p_meal_date = CURDATE();
    END IF;
    SET v_label = CONCAT(p_meal_type, ' on ', DATE_FORMAT(p_meal_date, '%a %e %b'));

    SELECT meal_id INTO v_meal_id
    FROM Meals
    WHERE meal_type = p_meal_type AND day_of_week = DAYNAME(p_meal_date)
    LIMIT 1;

    SELECT start_time INTO v_start_time
    FROM Meal_Timings
    WHERE meal_type = p_meal_type
    LIMIT 1;

    IF p_meal_date < CURDATE() THEN
        SELECT 'error' AS result, CONCAT('Cannot cancel ', v_label, ': that date has passed.') AS message;
    ELSEIF v_meal_id IS NULL THEN
        SELECT 'error' AS result, CONCAT('No menu found for ', v_label, '.') AS message;
    ELSEIF v_start_time IS NULL THEN
        SELECT 'error' AS result, CONCAT('No timing found for ', p_meal_type, '.') AS message;
    ELSEIF p_cutoff_minutes > 0
           AND TIMESTAMPDIFF(MINUTE, NOW(), TIMESTAMP(p_meal_date, v_start_time)) < p_cutoff_minutes THEN
        SELECT 'error' AS result,
               CONCAT('Cannot cancel ', v_label, ': cancellations close ',
                      IF(p_cutoff_minutes % 60 = 0,
                         CONCAT(p_cutoff_minutes DIV 60, ' hour(s)'),
                         CONCAT(p_cutoff_minutes, ' minutes')),
                      ' before the meal starts.') AS message;
    ELSE
        SELECT status INTO v_status
        FROM Tickets
        WHERE user_id = p_user_id AND meal_id = v_meal_id AND meal_date = p_meal_date
        LIMIT 1;

        IF v_status = 'Cancelled' THEN
            SELECT 'already' AS result, CONCAT(v_label, ' is already cancelled.') AS message;
        ELSE
            INSERT INTO Tickets (user_id, meal_id, meal_date, status)
            VALUES (p_user_id, v_meal_id, p_meal_date, 'Cancelled')
            ON DUPLICATE KEY UPDATE status = 'Cancelled', purchase_date = CURRENT_TIMESTAMP;

            SELECT 'cancelled' AS result, CONCAT(v_label, ' cancelled successfully!') AS message;
        END IF;
    END IF;
END //

-- Reserve every one of today's meals for every user who has no ticket yet.
CREATE PROCEDURE AutoReserveMeals()
BEGIN
    INSERT IGNORE INTO Tickets (user_id, meal_id, meal_date, status)
    SELECT u.user_id, m.meal_id, CURDATE(), 'Reserved'
    FROM Users u
    CROSS JOIN Meals m
    WHERE m.day_of_week = DAYNAME(CURDATE());
END //

DELIMITER ;
