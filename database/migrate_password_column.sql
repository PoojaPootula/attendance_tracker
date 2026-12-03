-- Run once against an existing database before deploying password hashing.
-- Existing plaintext passwords are upgraded automatically after a successful login.
ALTER TABLE residents
MODIFY COLUMN password VARCHAR(255) NULL;
