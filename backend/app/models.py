"""
SQLAlchemy ORM models for the ticketing system.

Two tables:
  - tickets: the core helpdesk ticket record
  - ticket_comments: an activity/notes log attached to a ticket (mirrors the
    "history" tab you see in real ticketing tools like Zendesk/Freshservice)
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, Enum
from sqlalchemy.orm import relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class TicketStatus(str, enum.Enum):
    open = "open"
    in_progress = "in_progress"
    resolved = "resolved"
    closed = "closed"


class TicketPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


class TicketCategory(str, enum.Enum):
    password_reset = "password_reset"
    printer_issue = "printer_issue"
    vpn_access = "vpn_access"
    software_install = "software_install"
    hardware_failure = "hardware_failure"
    network_connectivity = "network_connectivity"
    account_lockout = "account_lockout"
    email_issue = "email_issue"
    other = "other"


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(String, primary_key=True, default=_uuid)
    # Human-facing sequential reference (e.g. #0042), separate from the
    # internal UUID primary key — mirrors how real ticketing systems
    # (Zendesk, Freshservice) show a short reference number to agents
    # instead of the underlying record id.
    ticket_number = Column(Integer, nullable=False, unique=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False, default="")
    status = Column(Enum(TicketStatus), nullable=False, default=TicketStatus.open)
    priority = Column(Enum(TicketPriority), nullable=False, default=TicketPriority.medium)
    category = Column(Enum(TicketCategory), nullable=False, default=TicketCategory.other)
    requester_name = Column(String, nullable=False)
    assignee_name = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    comments = relationship(
        "TicketComment",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="TicketComment.created_at",
    )


class TicketComment(Base):
    __tablename__ = "ticket_comments"

    id = Column(String, primary_key=True, default=_uuid)
    ticket_id = Column(String, ForeignKey("tickets.id"), nullable=False)
    author = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    ticket = relationship("Ticket", back_populates="comments")
