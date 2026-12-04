SET @add_admin_whatsapp = IF(
    EXISTS(
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
            AND table_name = 'societies'
            AND column_name = 'admin_whatsapp'
    ),
    'SELECT 1',
    'ALTER TABLE societies ADD COLUMN admin_whatsapp VARCHAR(15) NULL AFTER city'
);
PREPARE add_admin_whatsapp_stmt FROM @add_admin_whatsapp;
EXECUTE add_admin_whatsapp_stmt;
DEALLOCATE PREPARE add_admin_whatsapp_stmt;
