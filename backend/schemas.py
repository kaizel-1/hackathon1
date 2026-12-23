from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class EmailAnalyzeRequest(BaseModel):
    subject: str = Field(..., min_length=1, description="Email subject line")
    body: str = Field(..., min_length=1, description="Email body content")
    sender_name: str = Field(..., min_length=1, description="Sender name")
    sender_email: str = Field(..., min_length=3, description="Sender email")
    save_to_inbox: Optional[bool] = Field(default=False, description="Whether to save analyzed email to inbox")

    @field_validator("subject", "body", "sender_name", "sender_email")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @field_validator("sender_email")
    @classmethod
    def _valid_email(cls, v: str) -> str:
        if "@" not in v or "." not in v.split("@", 1)[1]:
            raise ValueError("Sender email must be a valid email address")
        return v


class EmailAnalyzeResponse(BaseModel):
    category: str
    priority: str
    urgency_score: int
    confidence: float
    keywords: List[str]
    deadlines: List[str]
    action_items: List[str]
    recommended_next_action: str
    explanation: str
    suggested_reply: str
    model_used: str
    saved_email_id: Optional[int] = None


class PriorityUpdateRequest(BaseModel):
    priority: str = Field(..., pattern="^(Critical|High|Normal|Low)$")
    reason: Optional[str] = None


class EmailUpdateRequest(BaseModel):
    is_read: Optional[bool] = None
    is_starred: Optional[bool] = None


class TaskCreateRequest(BaseModel):
    email_id: Optional[int] = None
    title: str = Field(..., min_length=1)
    deadline: Optional[str] = None
    priority: str = Field(default="Normal", pattern="^(Critical|High|Normal|Low)$")


class TaskUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(Pending|Completed)$")


class ActionDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(Approved|Rejected)$")
    edited_content: Optional[str] = None


class SettingsUpdateRequest(BaseModel):
    dark_mode: Optional[bool] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    user_role: Optional[str] = None
    ai_sensitivity: Optional[str] = None
    auto_extract_tasks: Optional[bool] = None
    deadline_reminders: Optional[bool] = None
    critical_alerts: Optional[bool] = None


class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=6)
    role: Optional[str] = Field(default="User")


class UserLoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class ImapConnectRequest(BaseModel):
    email_address: str = Field(..., min_length=3)
    imap_host: str = Field(..., min_length=1)
    imap_port: int = Field(default=993, ge=1, le=65535)
    smtp_host: str = Field(..., min_length=1)
    smtp_port: int = Field(default=465, ge=1, le=65535)
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)
    use_ssl: bool = Field(default=True)
    verify_connection: bool = Field(default=False)


class ImapSyncRequest(BaseModel):
    account_id: Optional[int] = None
    limit: int = Field(default=10, ge=1, le=50)


class ActionSendRequest(BaseModel):
    provider: Optional[str] = Field(default="auto", pattern="^(auto|smtp|gmail)$")
    account_id: Optional[int] = None

