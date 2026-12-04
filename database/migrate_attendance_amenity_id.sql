-- Link attendance records to amenities while retaining the historical purpose text.
SET @add_attendance_amenity_id = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'attendance'
            AND column_name = 'amenity_id'
    ),
    'SELECT 1',
    'ALTER TABLE attendance ADD COLUMN amenity_id INT DEFAULT NULL'
);
PREPARE attendance_amenity_id_stmt FROM @add_attendance_amenity_id;
EXECUTE attendance_amenity_id_stmt;
DEALLOCATE PREPARE attendance_amenity_id_stmt;

SET @add_attendance_amenity_index = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.statistics
        WHERE table_schema = DATABASE()
            AND table_name = 'attendance'
            AND index_name = 'idx_attendance_amenity_id'
    ),
    'SELECT 1',
    'CREATE INDEX idx_attendance_amenity_id ON attendance (amenity_id)'
);
PREPARE attendance_amenity_index_stmt FROM @add_attendance_amenity_index;
EXECUTE attendance_amenity_index_stmt;
DEALLOCATE PREPARE attendance_amenity_index_stmt;

UPDATE attendance a
JOIN amenities am
    ON LOWER(TRIM(a.purpose)) = LOWER(TRIM(am.amenity_name))
SET a.amenity_id = am.amenity_id
WHERE a.amenity_id IS NULL;

SET @add_attendance_amenity_fk = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.table_constraints
        WHERE constraint_schema = DATABASE()
            AND table_name = 'attendance'
            AND constraint_name = 'fk_attendance_amenity'
            AND constraint_type = 'FOREIGN KEY'
    ),
    'SELECT 1',
    'ALTER TABLE attendance ADD CONSTRAINT fk_attendance_amenity FOREIGN KEY (amenity_id) REFERENCES amenities (amenity_id)'
);
PREPARE attendance_amenity_fk_stmt FROM @add_attendance_amenity_fk;
EXECUTE attendance_amenity_fk_stmt;
DEALLOCATE PREPARE attendance_amenity_fk_stmt;
