-- Add capacity and maintenance settings without replacing existing amenity data.
SET @add_amenity_capacity = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'amenities'
            AND column_name = 'max_capacity'
    ),
    'SELECT 1',
    'ALTER TABLE amenities ADD COLUMN max_capacity INT UNSIGNED DEFAULT NULL'
);
PREPARE amenity_capacity_stmt FROM @add_amenity_capacity;
EXECUTE amenity_capacity_stmt;
DEALLOCATE PREPARE amenity_capacity_stmt;

SET @add_amenity_maintenance = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'amenities'
            AND column_name = 'maintenance_mode'
    ),
    'SELECT 1',
    'ALTER TABLE amenities ADD COLUMN maintenance_mode BOOLEAN NOT NULL DEFAULT FALSE'
);
PREPARE amenity_maintenance_stmt FROM @add_amenity_maintenance;
EXECUTE amenity_maintenance_stmt;
DEALLOCATE PREPARE amenity_maintenance_stmt;

-- Normalize legacy text values (including "0"/"false") before making the field boolean.
UPDATE amenities
SET maintenance_mode = CASE
    WHEN LOWER(TRIM(COALESCE(CAST(maintenance_mode AS CHAR), '')))
        IN ('1', 'true', 'yes', 'on', 'under', 'maint')
    THEN 1
    ELSE 0
END;

ALTER TABLE amenities
    MODIFY COLUMN maintenance_mode BOOLEAN NOT NULL DEFAULT FALSE;
