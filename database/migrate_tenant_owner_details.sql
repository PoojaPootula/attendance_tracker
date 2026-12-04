-- Store an owner's contact details on tenant registration records.
SET @add_owner_name = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'residents'
            AND column_name = 'owner_name'
    ),
    'SELECT 1',
    'ALTER TABLE residents ADD COLUMN owner_name VARCHAR(100) NULL'
);
PREPARE add_owner_name_stmt FROM @add_owner_name;
EXECUTE add_owner_name_stmt;
DEALLOCATE PREPARE add_owner_name_stmt;

SET @add_owner_mobile = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'residents'
            AND column_name = 'owner_mobile'
    ),
    'SELECT 1',
    'ALTER TABLE residents ADD COLUMN owner_mobile VARCHAR(15) NULL'
);
PREPARE add_owner_mobile_stmt FROM @add_owner_mobile;
EXECUTE add_owner_mobile_stmt;
DEALLOCATE PREPARE add_owner_mobile_stmt;
