"""
Seed the helpdesk database with realistic sample tickets.

Run with:
    python seed.py

This wipes and recreates tables, then inserts ~15 sample tickets spanning
all statuses/priorities/categories, plus a couple of activity-log comments
on a few of them, so the UI has something meaningful to look at immediately
after `docker compose up`.
"""
import random
from datetime import datetime, timedelta

from app.database import Base, SessionLocal, engine
from app import models


def _dt(days_ago: int, hours_ago: int = 0) -> datetime:
    return datetime.utcnow() - timedelta(days=days_ago, hours=hours_ago)


SAMPLE_TICKETS = [
    dict(
        title="Cannot log in after password expired",
        description="User locked out of Windows login after password expiration prompt was ignored.",
        status=models.TicketStatus.closed,
        priority=models.TicketPriority.high,
        category=models.TicketCategory.password_reset,
        requester_name="J. Alvarez",
        assignee_name="Tier 1 - S. Nguyen",
        created_at=_dt(9),
        resolved_at=_dt(9, 2),
    ),
    dict(
        title="Office printer on 3rd floor jammed / offline",
        description="HP LaserJet in the 3rd floor print room shows 'offline' in the queue and won't print.",
        status=models.TicketStatus.resolved,
        priority=models.TicketPriority.low,
        category=models.TicketCategory.printer_issue,
        requester_name="M. Chen",
        assignee_name="Tier 1 - A. Chen",
        created_at=_dt(5),
        resolved_at=_dt(4, 20),
    ),
    dict(
        title="Need VPN access for new remote contractor",
        description="Contractor starting Monday needs VPN profile provisioned for remote access to the file share.",
        status=models.TicketStatus.in_progress,
        priority=models.TicketPriority.medium,
        category=models.TicketCategory.vpn_access,
        requester_name="R. Okafor (Manager)",
        assignee_name="Tier 2 - D. Patel",
        created_at=_dt(2),
    ),
    dict(
        title="Request to install Adobe Acrobat Pro",
        description="Legal team member needs Acrobat Pro for redlining contracts, currently only has Reader.",
        status=models.TicketStatus.open,
        priority=models.TicketPriority.low,
        category=models.TicketCategory.software_install,
        requester_name="K. Williams",
        assignee_name=None,
        created_at=_dt(1),
    ),
    dict(
        title="Laptop won't power on — suspected dead battery/charger",
        description="Dell Latitude no longer powers on even when plugged in. LED on charger brick is not lit either.",
        status=models.TicketStatus.open,
        priority=models.TicketPriority.high,
        category=models.TicketCategory.hardware_failure,
        requester_name="T. Osei",
        assignee_name="Tier 1 - S. Nguyen",
        created_at=_dt(0, 6),
    ),
    dict(
        title="Intermittent WiFi drops in conference room B",
        description="Users report WiFi disconnecting every 10-15 minutes specifically in conference room B during calls.",
        status=models.TicketStatus.in_progress,
        priority=models.TicketPriority.medium,
        category=models.TicketCategory.network_connectivity,
        requester_name="Front Desk",
        assignee_name="Tier 2 - D. Patel",
        created_at=_dt(3),
    ),
    dict(
        title="Account locked out after failed login attempts",
        description="AD account locked after 5 failed attempts; user says they typed the correct password.",
        status=models.TicketStatus.resolved,
        priority=models.TicketPriority.high,
        category=models.TicketCategory.account_lockout,
        requester_name="P. Grant",
        assignee_name="Tier 1 - A. Chen",
        created_at=_dt(6),
        resolved_at=_dt(6, -3),
    ),
    dict(
        title="New hire onboarding — provision accounts and hardware",
        description="New hire starting next week needs AD account, email, laptop imaging, and standard group memberships.",
        status=models.TicketStatus.open,
        priority=models.TicketPriority.medium,
        category=models.TicketCategory.other,
        requester_name="HR - L. Fischer",
        assignee_name=None,
        created_at=_dt(0, 3),
    ),
    dict(
        title="Outlook not syncing new emails",
        description="Outlook desktop client stuck showing 'trying to connect', mobile app receives mail fine.",
        status=models.TicketStatus.in_progress,
        priority=models.TicketPriority.medium,
        category=models.TicketCategory.email_issue,
        requester_name="N. Ibrahim",
        assignee_name="Tier 1 - S. Nguyen",
        created_at=_dt(1, 4),
    ),
    dict(
        title="Shared drive access request — Finance folder",
        description="Newly promoted analyst needs read/write access to \\\\fileserver\\Finance.",
        status=models.TicketStatus.closed,
        priority=models.TicketPriority.low,
        category=models.TicketCategory.other,
        requester_name="B. Torres",
        assignee_name="Tier 2 - D. Patel",
        created_at=_dt(12),
        resolved_at=_dt(11, 18),
    ),
    dict(
        title="Monitor flickering / possible display cable issue",
        description="Secondary monitor flickers intermittently; user already tried a different cable with no change.",
        status=models.TicketStatus.open,
        priority=models.TicketPriority.low,
        category=models.TicketCategory.hardware_failure,
        requester_name="C. Bianchi",
        assignee_name=None,
        created_at=_dt(0, 1),
    ),
    dict(
        title="VPN client disconnects every ~20 minutes from home",
        description="Remote worker reports VPN client drops consistently after ~20 minutes, has to manually reconnect.",
        status=models.TicketStatus.open,
        priority=models.TicketPriority.medium,
        category=models.TicketCategory.vpn_access,
        requester_name="S. Kowalski",
        assignee_name="Tier 2 - D. Patel",
        created_at=_dt(2, 10),
    ),
    dict(
        title="Can't reach internal wiki / DNS resolution failing",
        description="Multiple users on the 2nd floor can't resolve wiki.internal.local; other sites load fine.",
        status=models.TicketStatus.resolved,
        priority=models.TicketPriority.high,
        category=models.TicketCategory.network_connectivity,
        requester_name="Front Desk",
        assignee_name="Tier 2 - D. Patel",
        created_at=_dt(4),
        resolved_at=_dt(3, 20),
    ),
    dict(
        title="Request install of Slack for new department",
        description="Marketing department switching to Slack, needs it pushed to 8 workstations.",
        status=models.TicketStatus.open,
        priority=models.TicketPriority.low,
        category=models.TicketCategory.software_install,
        requester_name="Marketing - E. Sato",
        assignee_name=None,
        created_at=_dt(0, 8),
    ),
    dict(
        title="Password reset requested for service account",
        description="Scheduled task service account password expiring, needs reset and update in Task Scheduler.",
        status=models.TicketStatus.in_progress,
        priority=models.TicketPriority.high,
        category=models.TicketCategory.password_reset,
        requester_name="IT - Automated Alert",
        assignee_name="Tier 2 - D. Patel",
        created_at=_dt(0, 2),
    ),
]

COMMENTS_BY_TITLE = {
    "Cannot log in after password expired": [
        ("Tier 1 - S. Nguyen", "Confirmed AD account is expired-password locked, not disabled."),
        ("Tier 1 - S. Nguyen", "Reset password via ADUC, user confirmed successful login. Closing ticket."),
    ],
    "Office printer on 3rd floor jammed / offline": [
        ("Tier 1 - A. Chen", "Power cycled the printer and cleared a paper jam in tray 2."),
        ("Tier 1 - A. Chen", "Printer back online, test page printed successfully."),
    ],
    "Need VPN access for new remote contractor": [
        ("Tier 2 - D. Patel", "Waiting on manager approval for VPN group membership before provisioning."),
    ],
    "Intermittent WiFi drops in conference room B": [
        ("Tier 2 - D. Patel", "Checked AP logs, seeing repeated deauth events. Scheduling firmware update for that AP."),
    ],
    "Account locked out after failed login attempts": [
        ("Tier 1 - A. Chen", "Unlocked account in ADUC. Turned out caps lock was on for the user."),
    ],
    "Outlook not syncing new emails": [
        ("Tier 1 - S. Nguyen", "Recreated the Outlook profile, mail is syncing again. Monitoring for recurrence."),
    ],
    "VPN client disconnects every ~20 minutes from home": [
        ("Tier 2 - D. Patel", "Asked user for their home router make/model to check for MTU/idle-timeout mismatch."),
    ],
    "Can't reach internal wiki / DNS resolution failing": [
        ("Tier 2 - D. Patel", "Found stale DNS record pointing to decommissioned server. Corrected the A record."),
        ("Tier 2 - D. Patel", "2nd floor users confirmed wiki is reachable again."),
    ],
}


def run():
    print("Dropping and recreating tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        for i, data in enumerate(SAMPLE_TICKETS, start=1):
            ticket = models.Ticket(ticket_number=i, **data)
            db.add(ticket)
        db.commit()

        # Re-fetch to attach comments by title.
        for title, comments in COMMENTS_BY_TITLE.items():
            ticket = db.query(models.Ticket).filter(models.Ticket.title == title).first()
            if not ticket:
                continue
            for author, body in comments:
                db.add(models.TicketComment(ticket_id=ticket.id, author=author, body=body))
        db.commit()

        count = db.query(models.Ticket).count()
        print(f"Seeded {count} tickets.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
