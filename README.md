# PeerRelay — AirIce '26 Vibe Coding Challenge

PeerRelay is a student-to-student skill-exchange platform. Students can list skills they can teach, discover skills they want to learn, find complementary peers, request exchanges, schedule sessions, message partners, and submit evidence for skill assessments.

## Run locally

1. Install Python 3.11 or newer.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Configure the database connection using the `DATABASE_URL` environment variable or Streamlit secrets.
4. Start the app:

   ```bash
   streamlit run app.py
   ```

## Deployment

Deploy this repository with Streamlit Community Cloud using:

- Repository: `syedraaedhassan-svg/AIRICE`
- Branch: `main`
- Main file: `app.py`

Configure database and Google sign-in credentials in Streamlit Cloud secrets. Never commit credentials, passwords, API keys, or a local `.streamlit/secrets.toml` file.

## Source files

- `app.py` — Streamlit application, authentication, database models, skill marketplace, matching, exchanges, messaging, scheduling, and validation.
- `requirements.txt` — Python dependencies.

## Demo

The competition demonstration video will be added to this repository after the final recording is uploaded.
