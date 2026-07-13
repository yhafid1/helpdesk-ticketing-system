"""
Pydantic schemas used for request validation and response serialization.
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

from app.models import TicketCategory, TicketPriority, TicketStatus


# ---------- Comments ----------

class CommentCreate(BaseModel):
    author: str = Field(..., min_length=1, max_length=100)
    body: str = Field(..., min_length=1, max_length=4000)


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ticket_id: str
    author: str
    body: str
    created_at: datetime


# ---------- Tickets ----------

class TicketCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=8000)
    priority: TicketPriority = TicketPriority.medium
    category: TicketCategory = TicketCategory.other
    requester_name: str = Field(..., min_length=1, max_length=100)
    assignee_name: Optional[str] = None


class TicketUpdate(BaseModel):
    """Partial update: only fields the caller sets are applied."""
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    category: Optional[TicketCategory] = None
    assignee_name: Optional[str] = None
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=8000)
    # Allows explicitly reopening a closed ticket back to open/in_progress.
    force_reopen: bool = False


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ticket_number: int
    title: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    category: TicketCategory
    requester_name: str
    assignee_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None


class TicketDetailOut(TicketOut):
    comments: list[CommentOut] = []
