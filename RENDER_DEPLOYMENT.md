# Deploying CyberShield on Render

The root Dockerfile installs Tesseract and English, Hindi and Kannada language packs. Render must use the Docker runtime; its Python runtime does not build this Dockerfile.

For a new service, select **New → Blueprint**, connect this repository and select `render.yaml`. The blueprint requests a **paid Starter** web service and a **1 GB persistent disk**. Review Render's displayed pricing before creating it. It generates a private session secret and stores SQLite at `/var/data/cybershield.sqlite3` on the disk. Creating a new service does not copy data from an existing service.

Alternatively configure an existing paid Docker web service manually: use the root Dockerfile, attach a persistent disk at `/var/data`, set `CYBERSHIELD_DB_PATH=/var/data/cybershield.sqlite3`, and set `CYBERSHIELD_SECRET_KEY` to a long random secret. Do not change the secret after users have signed in unless you intend to invalidate their sessions. Mounting a fresh disk does not migrate an existing database: back it up and migrate it separately before switching paths.

In the Render Environment settings, optionally set `GROQ_API_KEY`, `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` using your own credentials. Do not put secrets in this repository. If using Google, add `https://YOUR-RENDER-HOST/auth/google/callback` to the OAuth client's authorized redirect URIs, replacing the host with the service's actual domain. Test with your authorized Google test user before relying on the integration.

The free Render web service plan has no persistent disk. Its local SQLite data can be lost whenever the service restarts, spins down or redeploys. Free Render Postgres requires adapting the application to PostgreSQL; setting `DATABASE_URL` alone does not switch this SQLite-based application to Postgres.

The included demo account uses publicly known credentials and is shared. Do not enter private information or use it for personal activity. Review account security and test all integrations before offering the service publicly.
