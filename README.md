# HomeLab Helpdesk & IT Automation Toolkit

A self-hosted IT helpdesk ticketing system paired with a library of tier-1/tier-2 automation scripts and a monitoring stack, built the way a small internal IT team would actually run one.

![Ticket queue](docs/homelab-01-ticket-list.png)

<details>
<summary>More screenshots</summary>

**Ticket detail with activity log**
![Ticket detail](docs/homelab-02-ticket-detail.png)

**New ticket form**
![New ticket](docs/homelab-03-new-ticket.png)

</details>

## Tech stack

FastAPI, SQLAlchemy, SQLite, Jinja2 + Tailwind (server-rendered, no JS build step), Prometheus, Grafana, Nginx, Docker Compose

## Architecture

```
Browser -> Nginx (:8080) -> FastAPI backend (:8000)
                          -> Grafana (:3000)  <- Prometheus (:9090) scrapes backend /metrics
```

The backend serves both a JSON API (`/api/tickets`) and the HTML UI from the same app. Prometheus scrapes `/metrics` every 10s, and a dashboard is pre-provisioned in Grafana so it's there on first boot, nothing to import by hand.

## Quick start

```bash
docker compose up --build
```

| URL | What it is |
|---|---|
| `localhost:8080` | Ticketing UI |
| `localhost:8080/grafana/` | Grafana (`admin` / `admin`) |
| `localhost:8000/docs` | Swagger docs |

The backend seeds ~15 sample tickets on first boot. Data persists in a Docker volume across restarts, delete the `helpdesk-data` volume to reset.

**Without Docker:**
```bash
cd backend
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload --port 8000
```

## Features

- Full ticket lifecycle: create, assign, comment, resolve, close
- Closed tickets can't be silently reopened, changing status requires an explicit `force_reopen` flag and rejects otherwise with a 409
- Activity log per ticket (author, timestamp, note)
- Filter by status, priority, or category from the ticket list
- REST API mirrors every UI action (`POST /api/tickets`, `PATCH /api/tickets/{id}`, etc.)

## IT automation scripts

Nine scripts in `scripts/`, each documented inline:

| Script | Description |
|---|---|
| `disk_space_alert.sh` / `.ps1` | Alerts if any mount/drive crosses a usage threshold |
| `log_error_scan.sh` | Scans a log file for error patterns, summarizes counts |
| `network_reachability_sweep.sh` | Pings a host list, reports up/down |
| `backup_rotation.sh` | Rotates dated backups, keeps the N newest |
| `user_onboarding_checklist.ps1` | Provisions a local user account, comments show the AD equivalent |
| `printer_queue_diagnostics.ps1` | Lists print jobs, flags and can clear stuck ones |
| `password_reset_helper.ps1` | Password reset/unlock flow, comments map to the AD equivalent |
| `uptime_report.sh` | Pulls uptime and request rate from Prometheus |

The Bash scripts were run against real filesystems, sample logs, and live hosts. The PowerShell scripts were run on Windows. The two Active Directory-flavored ones (`user_onboarding_checklist.ps1`, `password_reset_helper.ps1`) detect non-admin shells and drop into a safe dry-run mode instead of touching real accounts.

## Tests

```bash
cd backend
pip install -r requirements.txt
pytest -v
```

27 tests cover CRUD, filtering, comments, and the full status lifecycle including the reopen-guard behavior.

## What I'd add next

- Real auth (currently anyone who can reach the app can edit any ticket)
- Postgres + Alembic migrations instead of SQLite
- SLA timers and escalation rules
- Email notifications on status change
