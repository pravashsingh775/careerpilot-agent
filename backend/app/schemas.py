from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


APPLICATION_STATUSES = (
    "Interested",
    "To Apply",
    "Applied",
    "Assessment",
    "Interview",
    "Rejected",
    "Selected",
    "Archived",
)

SCAN_MODES = ("quick", "deep", "internship", "fulltime", "ai", "all")


def _clean_list(values: list[str]) -> list[str]:
    seen = set()
    cleaned = []
    for value in values:
        item = value.strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            cleaned.append(item)
    return cleaned


class ProfileUpdate(BaseModel):
    name: str = ""
    education: str = "B.Tech in Computer Science and Engineering (AI/ML)"
    institution: str = "ITM University"
    degree: str = "B.Tech"
    graduation_year: int = Field(default=2028, ge=1990, le=2040)
    academic_status: str = "Third year"
    cgpa: float = Field(default=8.64, ge=0.0, le=10.0)
    location: str = "Gwalior, Madhya Pradesh, India"
    career_interests: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)

    @field_validator("name", "education", "institution", "degree", "academic_status", "location")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("career_interests", "skills")
    @classmethod
    def _dedupe_items(cls, value: list[str]) -> list[str]:
        return _clean_list(value)


class ScanRequest(BaseModel):
    mode: Literal["quick", "deep", "internship", "fulltime", "ai", "all"] = "quick"
    location: str = ""
    company: str = ""
    verify_links: bool = True

    @field_validator("location", "company")
    @classmethod
    def _strip_optional(cls, value: str) -> str:
        return value.strip()


class TrackingUpdate(BaseModel):
    saved: Optional[bool] = None
    application_status: Optional[
        Literal[
            "Interested",
            "To Apply",
            "Applied",
            "Assessment",
            "Interview",
            "Rejected",
            "Selected",
            "Archived",
        ]
    ] = None


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    job_id: Optional[int] = None

    @field_validator("message")
    @classmethod
    def _strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned
