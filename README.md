# attendance_tracker

## Application structure

`app.py` remains the Flask entry point (`app:app`). The `attendance_app/` package
contains the app factory, domain services, and route Blueprints. Admin and home
pages are composed from Jinja partials under `templates/partials/`; their page
scripts are in `static/js/`.

The Admin **Amenities** section displays a printable QR code for each amenity.
Set `PUBLIC_BASE_URL` to the public HTTPS app URL (for example,
`https://avenly.onrender.com`) before printing production QR codes. If unset,
QR codes use the current request host.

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

## Existing database updates

Back up the application database before applying schema changes. If these updates have not
already been applied, run the matching scripts from `database/` against the same database
configured for the app:

- `migrate_amenity_activation.sql` adds the amenity enable/disable flag.
- `migrate_tenant_owner_details.sql` adds tenant owner contact fields.
- `migrate_attendance_amenity_id.sql` links attendance records to stable amenity IDs and
  enables the admin manual checkout action.