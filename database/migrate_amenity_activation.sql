-- Add an active flag so amenities can be disabled without losing attendance history.
SET @add_amenity_active = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'amenities'
            AND column_name = 'is_active'
    ),
    'SELECT 1',
    'ALTER TABLE amenities ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE'
);
PREPARE amenity_active_stmt FROM @add_amenity_active;
EXECUTE amenity_active_stmt;
DEALLOCATE PREPARE amenity_active_stmt;
