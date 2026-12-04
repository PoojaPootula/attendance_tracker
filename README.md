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

## Login sessions

Successful logins remain active for up to 30 days, refreshing while the user
continues using the app. Set `SESSION_COOKIE_SECURE=true` in the production
environment when serving the app over HTTPS, and keep `SECRET_KEY` set to the
same value across redeploys. Logging out clears the session.

## Society registration setup

1. Back up the database, then apply `database/migrate_society_registration.sql`.
2. Promote an approved account to super admin by setting both role flags:

   ```sql
   UPDATE residents
   SET is_admin = TRUE, is_super_admin = TRUE
   WHERE resident_id = 'YOUR_APPROVED_RESIDENT_ID';
   ```

3. Configure the super-admin WhatsApp number in the app environment, using the
   full international number (digits, including country code):

   ```text
   SUPER_ADMIN_WHATSAPP=919876543210
   ```

After signing in as super admin, add societies and their flats in **Societies & Flats**.
Residents can then select a society and one of its configured flats during registration.
If their society is missing, the registration page opens WhatsApp with a
pre-filled request to the configured super-admin number. The resident reviews
the message and taps **Send**; no email account or SMTP credentials are needed.

## New resident registration notifications

Apply `database/migrate_society_admin_whatsapp.sql` to add a WhatsApp contact for
each society. Configure the society administrator's international WhatsApp number
in **Admin → Societies & Flats**. Existing societies need this contact set before
their registration requests can trigger notifications.

Set these application environment variables for the Avenly WhatsApp Cloud API
sender and an approved WhatsApp message template:

```text
WHATSAPP_ACCESS_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=...
WHATSAPP_GRAPH_API_VERSION=vN.N
WHATSAPP_TEMPLATE_NAME=resident_registration_pending
WHATSAPP_TEMPLATE_LANGUAGE=en_US
```

The approved template must have three body parameters in this order: resident
name, flat number, and society name. If delivery fails, the registration remains
saved, the failure is logged, and the registration confirmation tells the
resident to contact the administrator directly.

## Existing database updates

Back up the application database before applying schema changes. If these updates have not
already been applied, run the matching scripts from `database/` against the same database
configured for the app:

- `migrate_amenity_activation.sql` adds the amenity enable/disable flag.
- `migrate_tenant_owner_details.sql` adds tenant owner contact fields.
- `migrate_attendance_amenity_id.sql` links attendance records to stable amenity IDs and
  enables the admin manual checkout action.
- `migrate_society_admin_whatsapp.sql` adds the per-society WhatsApp destination used
  for new resident registration notifications.