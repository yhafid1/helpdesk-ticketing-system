FROM python:3.12-slim

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# SQLite DB file lives here; mounted as a volume in docker-compose so data
# survives container restarts/rebuilds.
ENV DATABASE_URL=sqlite:////data/helpdesk.db
RUN mkdir -p /data

EXPOSE 8000

# Seed the database only on first boot (i.e. only if the SQLite file doesn't
# already exist) so that tickets created through the running app persist
# across container restarts/rebuilds instead of being wiped every time.
CMD ["sh", "-c", "test -f /data/helpdesk.db || python seed.py; uvicorn app.main:app --host 0.0.0.0 --port 8000"]
