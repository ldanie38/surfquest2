# SurfQuest

SurfQuest is a Flask app for coastal discovery, community posts, and surf conditions.

## Local setup

1. Use Python 3.9 or newer and install the pinned packages:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env`. Set a long random `FLASK_SECRET_KEY` and the local database values. The application intentionally refuses to start with an insecure default session key.

   ```powershell
   Copy-Item .env.example .env
   ```

3. Start the app:

   ```powershell
   python server.py
   ```

   Open `http://127.0.0.1:5001`.

## Forecasts

SurfQuest uses the Open-Meteo Marine API for wave and swell forecasts and the Open-Meteo Forecast API for wind, air temperature, and precipitation probability. No forecast API key is needed. The current page shows the next 24 hourly model forecasts. It does not claim those values are observations at a specific surf break, and it does not provide tide predictions.

The Open-Meteo free API is for non-commercial use, is limited to 10,000 calls per day, and has no uptime guarantee. Attribution is required. Check the current [Open-Meteo terms and pricing](https://open-meteo.com/en/pricing) before using this API commercially.

## Buoy readings

The results page also shows the latest wave height measured by the closest NOAA buoy, separately from the forecast. It uses buoys within 50 miles whose reading is less than 3 hours old, and says so when there isn't one. Coverage is mostly around the United States. Readings come from NOAA's National Data Buoy Center, need no API key, and are cached for 10 minutes.

## Database configuration

Production can provide `JAWSDB_URL`. Local development uses `DB_HOST`, `DB_USER`, `DB_PASSWORD`, and `DB_NAME`. Do not commit `.env` or credentials.

Google Places search remains optional and needs a valid `GOOGLE_API_KEY` if that feature is used. Forecast and location lookup do not use Google billing.
