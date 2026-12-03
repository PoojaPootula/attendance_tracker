-- Upgrade the previous single-notice table while preserving its current message.
ALTER TABLE announcements
    CHANGE COLUMN id announcement_id INT NOT NULL AUTO_INCREMENT,
    ADD COLUMN title VARCHAR(200) NOT NULL DEFAULT 'Community Notice'
        AFTER announcement_id,
    MODIFY COLUMN message TEXT NOT NULL,
    CHANGE COLUMN updated_at created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN created_by VARCHAR(50) DEFAULT NULL AFTER message,
    ADD COLUMN active BOOLEAN DEFAULT TRUE;
