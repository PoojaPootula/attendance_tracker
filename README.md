# attendance_tracker
Current Status

✅ Attendance Registration
✅ MySQL Integration
✅ Attendance Tracking
✅ Search Functionality

## Society registration setup

1. Back up the database, then apply `database/migrate_society_registration.sql`.
2. Promote an approved account to super admin by setting both role flags:

   ```sql
   UPDATE residents
   SET is_admin = TRUE, is_super_admin = TRUE
   WHERE resident_id = 'YOUR_APPROVED_RESIDENT_ID';
   ```

3. Configure the mail server in the app environment. Do not commit credentials:

   ```text
   SUPER_ADMIN_EMAIL=poojapootula@gmail.com
   SMTP_HOST=smtp.example.com
   SMTP_PORT=587
   SMTP_USERNAME=your-mail-account
   SMTP_PASSWORD=your-mail-password
   SMTP_FROM_EMAIL=your-mail-account
   SMTP_USE_TLS=true
   ```

After signing in as super admin, add societies and their flats in **Societies & Flats**.
Residents can then select a society and one of its configured flats during registration.
If their society is missing, the registration page emails a request to the configured super-admin address.