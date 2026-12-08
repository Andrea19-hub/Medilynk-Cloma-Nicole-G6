# Medilynk

Medilynk is a Django web application that connects medicine seekers with participating pharmacies. Seekers can search and filter real-time medicine availability, prices, locations, and pharmacy opening hours, while pharmacists and administrators manage listings, pharmacy profiles, and platform oversight.

## Live Deployment
- **Deployment Link:** https://medilynk.onrender.com
- **GitHub Repository:** https://github.com/Andrea19-hub/Medilynk-Cloma-Nicole-G6

## Tech Stack
- **Backend:** Python 3, Django, Gunicorn, WhiteNoise
- **Database:** PostgreSQL (Supabase)
- **Hosting:** Render
- **Frontend:** HTML5, CSS3, Bootstrap Icons, Vanilla JavaScript

## User Roles & Test Accounts
The following test accounts are configured on the live deployment for role-based verification (test passwords only):

| Role | Username | Email | Password | Access Scope |
| :--- | :--- | :--- | :--- | :--- |
| **Admin** | `medilynk` | `medilynk2026@gmail.com` | `medilynk2026` | Monitor platform activity, activate/deactivate pharmacies, moderate medicine listings, and manage user accounts |
| **Pharmacist / Pharmacy Owner** | `GreenCare` | `greencare@gmail.com` | `123november` | Manage pharmacy profile and perform CRUD and quick availability status updates (`Available`, `Low stock`, `Out of stock`) on medicine listings |
| **Seeker / Patient** | `andreya` | `andreacloma@gmail.com` | `2005_Cloma` | Search and filter medicines by name, generic name, strength, availability status, pharmacy, location, and open status |

## Deployment Steps Followed
1. **Production Settings:** Configured `config/settings.py` to load `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and Supabase PostgreSQL credentials from environment variables, and enabled `WhiteNoise` middleware for static file serving.
2. **Build & Production Server:** Added `gunicorn`, `whitenoise`, and `psycopg2-binary` to `requirements.txt`, and created `build.sh` to install dependencies, run `python manage.py collectstatic --noinput`, and apply database migrations (`python manage.py migrate`).
3. **Hosted Database (Supabase):** Connected the application to a hosted PostgreSQL database on Supabase with all schema migrations and sample pharmacy/medicine records applied.
4. **Web Service Deployment (Render):** Deployed the `main` branch of this public GitHub repository to Render (`https://medilynk.onrender.com`) using `chmod +x build.sh && ./build.sh` as the build command and `gunicorn config.wsgi:application` as the start command, then verified HTTPS access, role-based logins, core features, and the custom 404 error page.

## Local Setup

1. **Clone the repository**
   ```bash
   git clone (https://github.com/Andrea19-hub/Medilynk-Cloma-Nicole-G6.git)
   cd Medilynk-Cloma-Nicole-G6