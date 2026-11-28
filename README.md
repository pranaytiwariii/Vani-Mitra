# Vaani Coach

Voice-first language coach for Indian learners.

## Run

    docker compose up --build

Open http://localhost:8000. Health check: http://localhost:8000/health

The app starts without any API key. To enable AI features:

    cp .env.example .env
    # edit .env and set GEMINI_API_KEY

## Data

SQLite lives at `./data/app.db` (mounted into the container at `/data`).
