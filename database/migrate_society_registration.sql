-- Add account roles required for admin and super-admin authorization.
SET @add_is_admin = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'residents'
            AND column_name = 'is_admin'
    ),
    'SELECT 1',
    'ALTER TABLE residents ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE'
);
PREPARE add_is_admin_stmt FROM @add_is_admin;
EXECUTE add_is_admin_stmt;
DEALLOCATE PREPARE add_is_admin_stmt;

SET @add_is_super_admin = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'residents'
            AND column_name = 'is_super_admin'
    ),
    'SELECT 1',
    'ALTER TABLE residents ADD COLUMN is_super_admin BOOLEAN NOT NULL DEFAULT FALSE'
);
PREPARE add_is_super_admin_stmt FROM @add_is_super_admin;
EXECUTE add_is_super_admin_stmt;
DEALLOCATE PREPARE add_is_super_admin_stmt;

CREATE TABLE IF NOT EXISTS society_flats (
    flat_id INT NOT NULL AUTO_INCREMENT,
    society_id INT NOT NULL,
    flat_number VARCHAR(20) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (flat_id),
    UNIQUE KEY uq_society_flat (society_id, flat_number),
    CONSTRAINT fk_society_flats_society
        FOREIGN KEY (society_id) REFERENCES societies (society_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
