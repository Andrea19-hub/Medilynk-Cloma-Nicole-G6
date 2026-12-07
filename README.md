# Medilynk

Medilynk is a Django web application that connects medicine seekers with participating pharmacies. Seekers can search and filter real-time medicine availability, prices, locations, and pharmacy opening hours, while pharmacists and administrators manage listings, pharmacy profiles, and platform oversight.

## Tech Stack
- **Backend:** Python, Django
- **Database:** PostgreSQL (Supabase)
- **Frontend:** HTML5, CSS3, Bootstrap Icons, Vanilla JavaScript

## User Roles
- **Medicine Seeker (`seeker`):** Searches medicines by name, generic name, strength, availability status, pharmacy, location, and open status; views pharmacy details, opening hours, and contact numbers.
- **Pharmacy (`pharmacy`):** Manages pharmacy profile (name, location, contact number, opening hours, active status) and performs CRUD and quick availability status updates (`Available`, `Low stock`, `Out of stock`) on medicine listings.
- **Administrator (`admin`):** Monitors platform activity, activates/deactivates pharmacies, moderates medicine listings, and manages user accounts.

## Local Setup

1. **Clone the repository**
   ```bash
   git clone [https://github.com/Andrea19-hub/Medilynk-Cloma-Nicole-G6.git](https://github.com/Andrea19-hub/Medilynk-Cloma-Nicole-G6.git)
   cd Medilynk-Cloma-Nicole-G6