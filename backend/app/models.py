from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), default="")
    education = Column(String(300), default="")
    institution = Column(String(300), default="")
    degree = Column(String(200), default="")
    graduation_year = Column(Integer, default=2028)
    academic_status = Column(String(100), default="Third year")
    cgpa = Column(Float, default=8.64)
    location = Column(String(200), default="Gwalior, Madhya Pradesh, India")
    career_interests = Column(Text, default="")
    skills = Column(Text, default="")
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ResumeRecord(Base):
    __tablename__ = "resume_records"

    id = Column(Integer, primary_key=True)
    filename = Column(String(300), nullable=False)
    size_bytes = Column(Integer, default=0)
    page_count = Column(Integer, default=0)
    extracted_text = Column(Text, default="")
    structured_json = Column(Text, default="{}")
    ocr_used = Column(Boolean, default=False)
    error = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True)
    name = Column(String(300), nullable=False, index=True)
    website = Column(String(500), default="")
    career_page = Column(String(500), default="")
    category = Column(String(300), default="")
    industry = Column(String(300), default="")
    headquarters = Column(String(300), default="")
    source_url = Column(String(500), default="")
    jobs = relationship("Job", back_populates="company", cascade="all, delete-orphan")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_fit_score", "fit_score"),
        Index("ix_jobs_verification_status", "verification_status"),
        Index("ix_jobs_sample_saved", "sample", "saved"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"))
    title = Column(String(300), nullable=False)
    job_type = Column(String(100), default="Internship")
    location = Column(String(300), default="")
    mode = Column(String(50), default="Unknown")
    category = Column(String(200), default="")
    official_url = Column(String(1000), default="")
    application_url = Column(String(1000), default="")
    secondary_url = Column(String(1000), default="")
    description = Column(Text, default="")
    required_skills = Column(Text, default="")
    preferred_skills = Column(Text, default="")
    eligibility = Column(Text, default="")
    deadline = Column(String(100), default="")
    salary = Column(String(200), default="")
    posting_date = Column(String(100), default="")
    verification_status = Column(String(50), default="UNVERIFIED")
    eligibility_status = Column(String(100), default="Eligibility unclear")
    fit_score = Column(Integer, default=0)
    match_reason = Column(Text, default="")
    sample = Column(Boolean, default=False)
    saved = Column(Boolean, default=False)
    application_status = Column(String(50), default="Interested")
    checked_at = Column(DateTime(timezone=True), default=utc_now)
    company = relationship("Company", back_populates="jobs")


class ResearchSession(Base):
    __tablename__ = "research_sessions"

    id = Column(Integer, primary_key=True)
    mode = Column(String(100), default="quick")
    status = Column(String(50), default="completed")
    provider = Column(String(100), default="demo")
    coverage = Column(Text, default="[]")
    result_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utc_now)
