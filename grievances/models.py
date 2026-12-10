"""Operational data: grievances, their timeline, the AI audit log, work-orders, notifications, chat sessions."""
import secrets
import uuid

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.utils import timezone

from core.models import PRIORITY_CHOICES, Category, Department


class PolicyViolation(Exception):
    """Raised when code tries to do something the safety rules forbid (e.g. AI-closing a sensitive case)."""


class Status(models.TextChoices):
    SUBMITTED = "SUBMITTED", "Submitted"
    UNDER_HUMAN_REVIEW = "UNDER_HUMAN_REVIEW", "Under human review"
    ROUTED = "ROUTED", "Routed to department"
    RESOLVED_PENDING = "RESOLVED_PENDING", "Resolved – awaiting citizen confirmation"
    CLOSED = "CLOSED", "Closed"
    # NOTE: there is deliberately no REJECTED status. The AI can never reject a grievance.


OPEN_STATUSES = [Status.SUBMITTED, Status.UNDER_HUMAN_REVIEW, Status.ROUTED, Status.RESOLVED_PENDING]
DEMO_CHANNEL = "demo_seed"


class IncidentGroup(models.Model):
    """Several citizens reporting the same real-world problem. Each report keeps its own reference number,
    status and policy decision; the group only shares evidence (priority) and, for officers, one view of the incident."""

    code = models.CharField(max_length=20, unique=True, editable=False)
    category = models.ForeignKey(Category, null=True, on_delete=models.PROTECT, related_name="incident_groups")
    taluka = models.CharField(max_length=60, blank=True)
    locality = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    last_report_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-last_report_at"]

    def __str__(self) -> str:
        return self.code

    @classmethod
    def next_code(cls) -> str:
        year = timezone.now().year
        last = cls.objects.filter(code__startswith=f"INC-{year}-").order_by("-code").values_list("code", flat=True).first()
        n = int(last.rsplit("-", 1)[1]) + 1 if last else 1
        return f"INC-{year}-{n:04d}"

    @classmethod
    def create_next(cls, **fields) -> "IncidentGroup":
        """Create a group with the next free code. Two requests can pick the same code at the same moment; the database's unique
        constraint decides, and the loser simply tries the next number."""
        for _ in range(10):
            try:
                with transaction.atomic():
                    return cls.objects.create(code=cls.next_code(), **fields)
            except IntegrityError:
                continue
        raise RuntimeError("Could not allocate an incident code")


class Grievance(models.Model):
    reference_no = models.CharField(max_length=24, unique=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    channel = models.CharField(max_length=20, default="web_chat")
    language = models.CharField(max_length=4, default="en")
    original_text = models.TextField()
    description = models.TextField()
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT, related_name="grievances")
    taluka = models.CharField(max_length=60, blank=True)
    locality = models.CharField(max_length=80, blank=True)
    urgency = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="MEDIUM")
    people_affected = models.PositiveIntegerField(null=True, blank=True)
    missing_details = models.JSONField(default=list, blank=True)
    summary = models.CharField(max_length=300, blank=True)
    sentiment = models.CharField(max_length=10, default="neutral")
    sentiment_score = models.FloatField(default=0.0)

    status = models.CharField(max_length=24, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="MEDIUM")
    priority_score = models.FloatField(default=0.0)
    priority_breakdown = models.JSONField(default=dict, blank=True)

    # --- policy & decision evidence (all explainable) ---
    confidence = models.FloatField(default=0.0)
    sensitive = models.BooleanField(default=False)
    identity_hiding = models.BooleanField(default=False)
    requires_human_review = models.BooleanField(default=True)
    auto_resolved = models.BooleanField(default=False)
    policy_rule = models.TextField(blank=True)
    policy_reasons = models.JSONField(default=list, blank=True)
    retrieved_cases = models.JSONField(default=list, blank=True)
    ai_resolution_note = models.TextField(blank=True)
    intake_method = models.CharField(max_length=12, blank=True)
    intake_model = models.CharField(max_length=60, blank=True)

    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT, related_name="grievances")
    assignee = models.CharField(max_length=200, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    # optional, consented contact details (masked for identity-hiding cases)
    contact_name = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    consent_to_contact = models.BooleanField(default=False)

    embedding = models.JSONField(null=True, blank=True)
    embedding_model = models.CharField(max_length=80, blank=True)
    trace_id = models.CharField(max_length=40, blank=True)

    # --- v2: accounts, duplicate grouping, SLA tracking ---
    citizen = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="grievances")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_grievances")
    reporter_key = models.CharField(max_length=24, blank=True, db_index=True)  # stable pseudonym used to count *distinct* reporters
    group = models.ForeignKey(IncidentGroup, null=True, blank=True, on_delete=models.SET_NULL, related_name="members")
    duplicate_note = models.CharField(max_length=300, blank=True)
    recurrence_count = models.PositiveSmallIntegerField(default=0)
    sla_risk = models.FloatField(null=True, blank=True)
    sla_risk_note = models.CharField(max_length=300, blank=True)
    sla_alerted_at = models.DateTimeField(null=True, blank=True)
    escalated_at = models.DateTimeField(null=True, blank=True)
    # citizen feedback after the case is closed
    feedback_rating = models.PositiveSmallIntegerField(null=True, blank=True)
    feedback_comment = models.CharField(max_length=500, blank=True)
    feedback_at = models.DateTimeField(null=True, blank=True)

    # --- v4: where the citizen was when filing (only if they allowed it) and the human review step ---
    geo_lat = models.FloatField(null=True, blank=True)
    geo_lng = models.FloatField(null=True, blank=True)
    geo_accuracy_m = models.FloatField(null=True, blank=True)
    nearest_taluka = models.CharField(max_length=60, blank=True)  # taluka headquarters closest to the device position (a hint, not an address)
    reviewed_at = models.DateTimeField(null=True, blank=True)  # a person looked at the AI's routing and accepted or changed it
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_grievances")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.reference_no

    # -- helpers ------------------------------------------------------------------------------
    @classmethod
    def next_reference(cls) -> str:
        """NVR-2026-000123-K7Q2: running number + 4 random characters so references cannot be guessed."""
        year = timezone.now().year
        prefix = f"NVR-{year}-"
        last = cls.objects.filter(reference_no__startswith=prefix).order_by("-reference_no").values_list("reference_no", flat=True).first()
        n = int(last.split("-")[2]) + 1 if last else 1
        suffix = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(4))
        return f"{prefix}{n:06d}-{suffix}"

    def save(self, *args, **kwargs):
        # Defence in depth: the safety rule is enforced on the model too, not only in the agent.
        if self.sensitive and (self.auto_resolved or self.status == Status.CLOSED and self.ai_closed_flag):
            raise PolicyViolation("Sensitive grievances can never be auto-resolved or AI-closed.")
        if not self.reference_no:
            for _ in range(5):
                self.reference_no = self.next_reference()
                if not Grievance.objects.filter(reference_no=self.reference_no).exists():
                    break
        if kwargs.get("update_fields") is None and not args and self.pk and not self._state.adding and not kwargs.get("force_insert"):
            # Which incident a report belongs to is decided only by agents.grouping, under a lock, possibly while this report is
            # still being processed elsewhere. A full save must not write a stale, older value back over it.
            kwargs["update_fields"] = [f.name for f in self._meta.concrete_fields if not f.primary_key and f.name != "group"]
        super().save(*args, **kwargs)

    ai_closed_flag = False  # transient marker set by the action layer when the AI actor closes a case

    @property
    def masked_reference(self) -> str:
        """Reference without its secret suffix – safe for public trace views."""
        return self.reference_no.rsplit("-", 1)[0] + "-••••"

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_STATUSES

    @property
    def sla_state(self) -> str:
        if not self.due_at or not self.is_open:
            return "n/a"
        return "breached" if timezone.now() > self.due_at else "on_track"


class GrievanceEvent(models.Model):
    grievance = models.ForeignKey(Grievance, on_delete=models.CASCADE, related_name="events")
    timestamp = models.DateTimeField(default=timezone.now)
    actor = models.CharField(max_length=60)  # AI_SYSTEM | CITIZEN | HUMAN_OFFICER | SYSTEM
    kind = models.CharField(max_length=30)
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24, blank=True)
    message = models.TextField(blank=True)

    class Meta:
        ordering = ["timestamp", "id"]


class AuditLog(models.Model):
    """Append-only. Every AI action is recorded under the reserved actor AI_SYSTEM.

    Required format: { actor, model, confidence, timestamp, reasoning }.
    """

    ACTORS = [("AI_SYSTEM", "AI_SYSTEM"), ("HUMAN_OFFICER", "HUMAN_OFFICER"), ("CITIZEN", "CITIZEN"), ("SYSTEM", "SYSTEM")]
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    actor = models.CharField(max_length=20, choices=ACTORS, db_index=True)
    actor_name = models.CharField(max_length=80, blank=True)
    agent = models.CharField(max_length=60, blank=True)
    model = models.CharField(max_length=80, blank=True)
    confidence = models.FloatField(null=True, blank=True)
    action = models.CharField(max_length=60)
    tool = models.CharField(max_length=60, blank=True)
    target = models.CharField(max_length=40, blank=True, db_index=True)  # grievance reference
    policy_rule = models.TextField(blank=True)
    reasoning = models.TextField(blank=True)
    payload = models.JSONField(default=dict, blank=True)
    trace_id = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["-timestamp", "-id"]

    def save(self, *args, **kwargs):
        if self.pk:
            raise PolicyViolation("Audit log entries are append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PolicyViolation("Audit log entries cannot be deleted.")

    def as_spec(self) -> dict:
        """One record per action, always with actor, model, confidence, time and reasoning."""
        return {
            "actor": self.actor, "model": self.model, "confidence": self.confidence,
            "timestamp": self.timestamp.isoformat(), "reasoning": self.reasoning,
        }


class WorkOrder(models.Model):
    grievance = models.ForeignKey(Grievance, on_delete=models.CASCADE, related_name="work_orders")
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    kind = models.CharField(max_length=20, default="ROUTING")  # ROUTING | ESCALATION | REOPEN
    mock_webhook_id = models.CharField(max_length=60)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=24, default="QUEUED")  # MOCK_DISPATCHED | DISPATCHED | FAILED
    response = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class Notification(models.Model):
    CHANNELS = [("email", "Email"), ("whatsapp", "WhatsApp"), ("sms", "SMS"), ("inapp", "In-app")]
    grievance = models.ForeignKey(Grievance, on_delete=models.CASCADE, related_name="notifications")
    channel = models.CharField(max_length=10, choices=CHANNELS)
    recipient_masked = models.CharField(max_length=80, blank=True)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    status = models.CharField(max_length=20, default="SIMULATED")  # SIMULATED | SENT | FAILED
    provider = models.CharField(max_length=30, default="simulated")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class ChatSession(models.Model):
    session_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    language = models.CharField(max_length=4, default="en")
    state = models.CharField(max_length=20, default="collecting")  # collecting | awaiting_confirm | submitted
    messages = models.JSONField(default=list)
    collected_text = models.TextField(blank=True)
    asked = models.PositiveSmallIntegerField(default=0)
    draft = models.JSONField(default=dict, blank=True)
    grievance = models.ForeignKey(Grievance, null=True, blank=True, on_delete=models.SET_NULL)


class ContactMessage(models.Model):
    """Messages sent through the public contact form (not grievances)."""

    created_at = models.DateTimeField(default=timezone.now)
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=160, blank=True)
    message = models.TextField(max_length=2000)

    class Meta:
        ordering = ["-created_at"]


def _photo_token() -> str:
    import secrets

    return secrets.token_urlsafe(18)


class Attachment(models.Model):
    """A photo on a grievance. Re-encoded and stripped of metadata before it is stored (see agents/images.py).

    The bytes live in the database by default (works everywhere, including serverless hosting) or on Cloudinary
    when it is configured. The random token makes the URL unguessable; it is the only thing that grants access.
    """
    BEFORE, AFTER = "BEFORE", "AFTER"
    grievance = models.ForeignKey(Grievance, on_delete=models.CASCADE, related_name="attachments")
    kind = models.CharField(max_length=6, choices=[(BEFORE, "Before"), (AFTER, "After")])
    token = models.CharField(max_length=32, unique=True, default=_photo_token, editable=False)
    content_type = models.CharField(max_length=30, default="image/jpeg")
    size_bytes = models.PositiveIntegerField(default=0)
    width = models.PositiveSmallIntegerField(default=0)
    height = models.PositiveSmallIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True)
    dhash = models.CharField(max_length=16, blank=True)
    data = models.BinaryField(null=True, blank=True, editable=False)
    remote_url = models.URLField(max_length=300, blank=True)
    remote_id = models.CharField(max_length=120, blank=True)
    caption = models.CharField(max_length=140, blank=True)
    uploaded_by_role = models.CharField(max_length=14, default="CITIZEN")  # CITIZEN | HUMAN_OFFICER
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    verification = models.JSONField(default=dict, blank=True)
    # v4: signals about where the photo came from (device position, camera details, reuse, AI-tool markers). Staff only, never the citizen.
    provenance = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]


class InternalNote(models.Model):
    """Notes between staff. Never shown to the citizen."""
    grievance = models.ForeignKey(Grievance, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    author_name = models.CharField(max_length=120, blank=True)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]
