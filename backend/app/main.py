"""
HomeLab Helpdesk Toolkit - FastAPI application.

Serves both:
  - a JSON REST API under /api/... for tickets/comments
  - a server-rendered HTML UI (Jinja2 + Tailwind via CDN) at / for the
    actual browsable helpdesk app

Also exposes /health (liveness) and /metrics (Prometheus scrape target).
"""
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import crud, models, schemas
from app.database import Base, engine, get_db

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="HomeLab Helpdesk & IT Automation Toolkit",
    description="A lightweight, self-hosted IT helpdesk ticketing system.",
    version="1.0.0",
)

# Create tables on startup (fine for a SQLite demo app; a real deployment
# would use Alembic migrations).
Base.metadata.create_all(bind=engine)

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# ---------------------------------------------------------------------------
# Prometheus instrumentation
# ---------------------------------------------------------------------------
try:
    from prometheus_fastapi_instrumentator import Instrumentator

    Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
except ImportError:  # pragma: no cover - fallback if the dep isn't installed
    from fastapi.responses import PlainTextResponse

    @app.get("/metrics", include_in_schema=False)
    def metrics_fallback():
        return PlainTextResponse("# prometheus_fastapi_instrumentator not installed\n")


@app.get("/health", tags=["ops"])
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------

api_status_values = {s.value for s in models.TicketStatus}


@app.post("/api/tickets", response_model=schemas.TicketOut, status_code=201, tags=["api"])
def api_create_ticket(payload: schemas.TicketCreate, db: Session = Depends(get_db)):
    return crud.create_ticket(db, payload)


@app.get("/api/tickets", response_model=list[schemas.TicketOut], tags=["api"])
def api_list_tickets(
    status: models.TicketStatus | None = None,
    priority: models.TicketPriority | None = None,
    category: models.TicketCategory | None = None,
    db: Session = Depends(get_db),
):
    return crud.list_tickets(db, status=status, priority=priority, category=category)


@app.get("/api/tickets/{ticket_id}", response_model=schemas.TicketDetailOut, tags=["api"])
def api_get_ticket(ticket_id: str, db: Session = Depends(get_db)):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


@app.patch("/api/tickets/{ticket_id}", response_model=schemas.TicketOut, tags=["api"])
def api_update_ticket(ticket_id: str, payload: schemas.TicketUpdate, db: Session = Depends(get_db)):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    try:
        return crud.update_ticket(db, ticket, payload)
    except crud.InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.delete("/api/tickets/{ticket_id}", status_code=204, tags=["api"])
def api_delete_ticket(ticket_id: str, db: Session = Depends(get_db)):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    crud.delete_ticket(db, ticket)
    return None


@app.post("/api/tickets/{ticket_id}/comments", response_model=schemas.CommentOut, status_code=201, tags=["api"])
def api_add_comment(ticket_id: str, payload: schemas.CommentCreate, db: Session = Depends(get_db)):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return crud.add_comment(db, ticket, payload)


# ---------------------------------------------------------------------------
# Server-rendered HTML UI
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse, tags=["ui"])
def ui_ticket_list(
    request: Request,
    status: str = "",
    priority: str = "",
    category: str = "",
    db: Session = Depends(get_db),
):
    status_enum = models.TicketStatus(status) if status in api_status_values else None
    priority_enum = models.TicketPriority(priority) if priority in {p.value for p in models.TicketPriority} else None
    category_enum = models.TicketCategory(category) if category in {c.value for c in models.TicketCategory} else None

    tickets = crud.list_tickets(db, status=status_enum, priority=priority_enum, category=category_enum)
    return templates.TemplateResponse(
        request,
        "ticket_list.html",
        {
            "tickets": tickets,
            "statuses": list(models.TicketStatus),
            "priorities": list(models.TicketPriority),
            "categories": list(models.TicketCategory),
            "filter_status": status,
            "filter_priority": priority,
            "filter_category": category,
        },
    )


@app.get("/new", response_class=HTMLResponse, tags=["ui"])
def ui_new_ticket_form(request: Request):
    return templates.TemplateResponse(
        request,
        "new_ticket.html",
        {
            "priorities": list(models.TicketPriority),
            "categories": list(models.TicketCategory),
        },
    )


@app.post("/new", tags=["ui"])
def ui_new_ticket_submit(
    request: Request,
    title: str = Form(...),
    description: str = Form(""),
    priority: str = Form("medium"),
    category: str = Form("other"),
    requester_name: str = Form(""),
    assignee_name: str = Form(""),
    db: Session = Depends(get_db),
):
    payload = schemas.TicketCreate(
        title=title,
        description=description,
        priority=models.TicketPriority(priority),
        category=models.TicketCategory(category),
        requester_name=requester_name,
        assignee_name=assignee_name or None,
    )
    ticket = crud.create_ticket(db, payload)
    return RedirectResponse(url=f"/tickets/{ticket.id}", status_code=303)


@app.get("/tickets/{ticket_id}", response_class=HTMLResponse, tags=["ui"])
def ui_ticket_detail(request: Request, ticket_id: str, db: Session = Depends(get_db)):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return templates.TemplateResponse(
        request,
        "ticket_detail.html",
        {
            "ticket": ticket,
            "statuses": list(models.TicketStatus),
            "priorities": list(models.TicketPriority),
        },
    )


@app.post("/tickets/{ticket_id}/update", tags=["ui"])
def ui_ticket_update(
    request: Request,
    ticket_id: str,
    status: str = Form(""),
    priority: str = Form(""),
    assignee_name: str = Form(""),
    force_reopen: bool = Form(False),
    db: Session = Depends(get_db),
):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    payload = schemas.TicketUpdate(
        status=models.TicketStatus(status) if status else None,
        priority=models.TicketPriority(priority) if priority else None,
        assignee_name=assignee_name or None,
        force_reopen=force_reopen,
    )
    try:
        crud.update_ticket(db, ticket, payload)
    except crud.InvalidTransitionError:
        # Redirect back with a query flag the template can show as a banner.
        return RedirectResponse(url=f"/tickets/{ticket_id}?error=closed", status_code=303)
    return RedirectResponse(url=f"/tickets/{ticket_id}", status_code=303)


@app.post("/tickets/{ticket_id}/comments", tags=["ui"])
def ui_add_comment(
    request: Request,
    ticket_id: str,
    author: str = Form(...),
    body: str = Form(...),
    db: Session = Depends(get_db),
):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    crud.add_comment(db, ticket, schemas.CommentCreate(author=author, body=body))
    return RedirectResponse(url=f"/tickets/{ticket_id}", status_code=303)


@app.post("/tickets/{ticket_id}/delete", tags=["ui"])
def ui_delete_ticket(ticket_id: str, db: Session = Depends(get_db)):
    ticket = crud.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    crud.delete_ticket(db, ticket)
    return RedirectResponse(url="/", status_code=303)
