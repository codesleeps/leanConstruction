from sqlalchemy import Column, Integer, String, DateTime, Date, Float, Text, ForeignKey, Boolean
from sqlalchemy.orm import relationship, Mapped
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime, timezone

Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = Column(Integer, primary_key=True, index=True)
    email: Mapped[str] = Column(String, unique=True, index=True)
    hashed_password: Mapped[str] = Column(String)
    full_name: Mapped[str] = Column(String)
    company: Mapped[str] = Column(String)
    role: Mapped[str] = Column(String)  # e.g., 'admin', 'manager', 'worker'
    created_at: Mapped[datetime] = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    is_active: Mapped[int] = Column(Integer, default=1)

    # Onboarding fields
    is_onboarded: Mapped[bool] = Column(Boolean, default=False)
    onboarding_completed_at: Mapped[datetime | None] = Column(DateTime, nullable=True)
    company_size: Mapped[str] = Column(String)  # 'small' (3-10), 'medium' (10-50), 'enterprise' (50+)
    construction_type: Mapped[str] = Column(String)  # 'residential', 'commercial', 'infrastructure', 'industrial'
    phone_number: Mapped[str | None] = Column(String, nullable=True)
    onboarding_step: Mapped[int] = Column(Integer, default=0)  # Track onboarding progress (0-5)
    email_verified: Mapped[bool] = Column(Boolean, default=False)
    last_login: Mapped[datetime | None] = Column(DateTime, nullable=True)
    demo_account: Mapped[bool] = Column(Boolean, default=False)  # Mark as demo account
    trial_expires_at: Mapped[datetime | None] = Column(DateTime, nullable=True)

    # White-label options — applied to exported reports (weekly PDF / Excel)
    brand_name: Mapped[str | None] = Column(String(120), nullable=True)
    brand_color: Mapped[str | None] = Column(String(16), nullable=True)  # #RRGGBB
    brand_footer: Mapped[str | None] = Column(String(200), nullable=True)
    brand_logo_url: Mapped[str | None] = Column(String(300), nullable=True)

    projects = relationship("Project", back_populates="owner")
    onboarding_events = relationship("OnboardingEvent", back_populates="user")

    chat_conversations = relationship("ChatConversation", back_populates="user")

class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(Text)
    owner_id = Column(Integer, ForeignKey("users.id"))
    status = Column(String, default="active")  # 'active', 'completed', 'on_hold'
    budget = Column(Float)
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    owner = relationship("User", back_populates="projects")
    tasks = relationship("Task", back_populates="project")
    waste_logs = relationship("WasteLog", back_populates="project")

class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), index=True)
    name = Column(String)
    description = Column(Text)
    status = Column(String, default="pending")  # 'pending', 'in_progress', 'completed'
    priority = Column(String, default="medium")  # 'low', 'medium', 'high'
    assigned_to = Column(Integer, ForeignKey("users.id"))
    estimated_hours = Column(Float)
    actual_hours = Column(Float)
    # Programme fields (populated by CSV/Excel import; nullable for legacy rows)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    progress = Column(Float, nullable=True)  # 0-100
    # Last Planner: why a task committed for the week was not completed
    blocker_reason = Column(String(120), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    project = relationship("Project", back_populates="tasks")

class WasteLog(Base):
    __tablename__ = "waste_logs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), index=True)
    waste_type = Column(String)  # e.g., 'defects', 'waiting', 'transportation'
    description = Column(Text)
    impact_cost = Column(Float)
    impact_time = Column(Float)  # in hours
    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    resolved_at = Column(DateTime, nullable=True)

    project = relationship("Project", back_populates="waste_logs")

class OnboardingEvent(Base):
    __tablename__ = "onboarding_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    event_type = Column(String)  # 'signup', 'email_verified', 'profile_completed', 'first_project', 'feature_used'
    event_data = Column(Text)  # JSON string with event details
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="onboarding_events")

class EmailNotification(Base):
    __tablename__ = "email_notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    email_type = Column(String)  # 'welcome', 'onboarding_guide', 'progress_update', 'feature_announcement', 'reengagement'
    subject = Column(String)
    content = Column(Text)
    sent_at = Column(DateTime, nullable=True)
    opened_at = Column(DateTime, nullable=True)
    clicked_at = Column(DateTime, nullable=True)
    status = Column(String, default="pending")  # 'pending', 'sent', 'opened', 'clicked', 'bounced'

    user = relationship("User")

class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    lead_name = Column(String)
    lead_email = Column(String)
    lead_phone = Column(String, nullable=True)
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    status = Column(String, default="scheduled")  # 'scheduled', 'cancelled', 'completed'
    notes = Column(Text, nullable=True)
    meeting_link = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    user = relationship("User")

class ChatConversation(Base):
    __tablename__ = "chat_conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    session_id = Column(String, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="chat_conversations")
    messages = relationship("ChatMessage", back_populates="conversation")

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("chat_conversations.id"), index=True)
    role = Column(String)  # 'user' or 'bot'
    content = Column(Text)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    intent_classification = Column(String, nullable=True)

    conversation = relationship("ChatConversation", back_populates="messages")

class MLUsageLog(Base):
    __tablename__ = "ml_usage_logs"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String, index=True)  # e.g., 'llama3', 'gpt-4', 'resnet-50'
    endpoint = Column(String)  # e.g., '/api/v1/ml/analyze-waste'
    tokens_input = Column(Integer, default=0)
    tokens_output = Column(Integer, default=0)
    latency_ms = Column(Float)
    error_occurred = Column(Boolean, default=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)


class UserFeedback(Base):
    """Product feedback captured from the website/dashboard widget."""
    __tablename__ = "user_feedback"

    id = Column(Integer, primary_key=True, index=True)
    rating = Column(Integer, nullable=True)  # 1 = thumbs up, -1 = thumbs down
    comment = Column(Text, nullable=True)
    page = Column(String, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_email = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class PageView(Base):
    """Lightweight, cookie-free page view counter for the public site."""
    __tablename__ = "page_views"

    id = Column(Integer, primary_key=True, index=True)
    path = Column(String(255), nullable=False)
    referrer = Column(String(255), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

class IntegrationConnection(Base):
    """A user's OAuth connection to a third-party construction tool.

    Tokens are Fernet-encrypted (app.integrations.tokens) before storage.
    external_id holds the vendor-side account/company/hub id needed to scope
    API calls (Procore company id, QuickBooks realmId, ACC hub id).
    """
    __tablename__ = "integration_connections"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    provider = Column(String(50), nullable=False, index=True)
    access_token = Column(Text, nullable=False)
    refresh_token = Column(Text, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    external_id = Column(String(255), nullable=True)
    external_name = Column(String(255), nullable=True)
    scopes = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_synced_at = Column(DateTime, nullable=True)


class FuelDelivery(Base):
    """One fuel delivery into a site bowser/tank (from the user's own delivery log)."""
    __tablename__ = "fuel_deliveries"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), index=True, nullable=False)
    delivered_on = Column(Date, nullable=False)
    bowser = Column(String, nullable=False)
    litres = Column(Float, nullable=False)
    invoice_no = Column(String, nullable=True)
    supplier = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class FuelUsage(Base):
    """Plant fuel accounted for on a day: engine hours x burn rate (L/h)."""
    __tablename__ = "fuel_usage"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), index=True, nullable=False)
    used_on = Column(Date, nullable=False)
    bowser = Column(String, nullable=False)
    plant = Column(String, nullable=False)
    hours = Column(Float, nullable=False)
    burn_rate_lph = Column(Float, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class SupportTicket(Base):
    """Support request raised from the in-app Help panel."""
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    user_email = Column(String(255), nullable=True)
    subject = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    priority = Column(String(20), default="normal", nullable=False)
    status = Column(String(20), default="open", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class OutboundWebhook(Base):
    """User-defined outbound webhook — the 'custom integration' path.

    POSTs JSON to the customer's own endpoint when subscribed events fire
    (e.g. report.generated), signed with HMAC-SHA256 when a secret is set.
    """
    __tablename__ = "outbound_webhooks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    url = Column(String(500), nullable=False)
    events = Column(String(200), nullable=False, default="report.generated")
    secret = Column(String(120), nullable=True)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    last_sent_at = Column(DateTime, nullable=True)
    last_status = Column(Integer, nullable=True)
