"""
Business logic / data-access layer, kept separate from the route handlers so
it's easy to unit test in isolation.

Status-transition rules (mirrors how real helpdesk tools behave):
  - Any ticket can move between open <-> in_progress <-> resolved freely.
  - Once a ticket is `closed`, it is considered final. Moving it back to
    open/in_progress requires the caller to explicitly pass force_reopen=True
    on the update request (models a "reopen ticket" action a tech deliberately
    takes, rather than an accidental status flip).
  - resolved_at is stamped the moment status becomes `resolved` and is
    cleared again if the ticket is reopened past that point.
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models, schemas


class InvalidTransitionError(Exception):
    """Raised when a status change violates the ticket lifecycle rules."""


def _next_ticket_number(db: Session) -> int:
    current_max = db.query(func.max(models.Ticket.ticket_number)).scalar()
    return (current_max or 0) + 1


def create_ticket(db: Session, data: schemas.TicketCreate) -> models.Ticket:
    ticket = models.Ticket(
        ticket_number=_next_ticket_number(db),
        title=data.title,
        description=data.description,
        priority=data.priority,
        category=data.category,
        requester_name=data.requester_name,
        assignee_name=data.assignee_name,
        status=models.TicketStatus.open,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def list_tickets(
    db: Session,
    status: Optional[models.TicketStatus] = None,
    priority: Optional[models.TicketPriority] = None,
    category: Optional[models.TicketCategory] = None,
) -> list[models.Ticket]:
    query = db.query(models.Ticket)
    if status is not None:
        query = query.filter(models.Ticket.status == status)
    if priority is not None:
        query = query.filter(models.Ticket.priority == priority)
    if category is not None:
        query = query.filter(models.Ticket.category == category)
    return query.order_by(models.Ticket.created_at.desc()).all()


def get_ticket(db: Session, ticket_id: str) -> Optional[models.Ticket]:
    return db.query(models.Ticket).filter(models.Ticket.id == ticket_id).first()


def update_ticket(
    db: Session, ticket: models.Ticket, data: schemas.TicketUpdate
) -> models.Ticket:
    if data.title is not None:
        ticket.title = data.title
    if data.description is not None:
        ticket.description = data.description
    if data.priority is not None:
        ticket.priority = data.priority
    if data.category is not None:
        ticket.category = data.category
    if data.assignee_name is not None:
        ticket.assignee_name = data.assignee_name

    if data.status is not None:
        _apply_status_change(ticket, data.status, force_reopen=data.force_reopen)

    ticket.updated_at = datetime.utcnow()
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def _apply_status_change(
    ticket: models.Ticket, new_status: models.TicketStatus, force_reopen: bool
) -> None:
    old_status = ticket.status

    if old_status == models.TicketStatus.closed and new_status != models.TicketStatus.closed:
        if not force_reopen:
            raise InvalidTransitionError(
                "Ticket is closed. Set force_reopen=true to reopen it."
            )

    ticket.status = new_status

    if new_status == models.TicketStatus.resolved:
        ticket.resolved_at = datetime.utcnow()
    elif new_status in (models.TicketStatus.open, models.TicketStatus.in_progress):
        # Reopening (or moving back to in-progress) clears any prior
        # resolved timestamp since the ticket is active again.
        ticket.resolved_at = None
    # Moving to `closed` intentionally leaves resolved_at as-is: a ticket
    # can be closed directly without ever passing through resolved, but if
    # it *was* resolved first we keep that historical timestamp.


def delete_ticket(db: Session, ticket: models.Ticket) -> None:
    db.delete(ticket)
    db.commit()


def add_comment(
    db: Session, ticket: models.Ticket, data: schemas.CommentCreate
) -> models.TicketComment:
    comment = models.TicketComment(
        ticket_id=ticket.id,
        author=data.author,
        body=data.body,
    )
    db.add(comment)
    ticket.updated_at = datetime.utcnow()
    db.add(ticket)
    db.commit()
    db.refresh(comment)
    return comment
