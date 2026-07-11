"""
ApplicationLogKeeper definition file.

Purpose:
    ApplicationLogKeeper records job applications, links them back to JobScout leads
    and ResumeTailor resume versions, tracks application status, and manages resume
    retention/archive rules.

Recommended location:
    agents/application_log_keeper_definition.py

Notes:
    This file defines the agent contract only. It does not directly scrape job links,
    move files, or update a database. A separate runner can import these models/rules
    and use them to create/update application records.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, HttpUrl


# -----------------------------------------------------------------------------
# Enums
# -----------------------------------------------------------------------------

class ApplicationStatus(str, Enum):
    APPLIED = "applied"
    CONFIRMATION_RECEIVED = "confirmation_received"
    RECRUITER_SCREEN = "recruiter_screen"
    INTERVIEWING = "interviewing"
    ASSESSMENT = "assessment"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    NO_RESPONSE = "no_response"
    CLOSED_OR_STALE = "closed_or_stale"
    NEEDS_REVIEW = "needs_review"


class ResumeRetentionStatus(str, Enum):
    KEEP_ACTIVE = "keep_active"
    ARCHIVE = "archive"
    ELIGIBLE_FOR_DELETE = "eligible_for_delete"
    DO_NOT_DELETE = "do_not_delete"


class ApplicationSource(str, Enum):
    JOBSCOUT = "jobscout"
    MANUAL_LINK = "manual_link"
    MANUAL_ENTRY = "manual_entry"
    REFERRAL = "referral"
    RECRUITER = "recruiter"


# -----------------------------------------------------------------------------
# Input models
# -----------------------------------------------------------------------------

class AppliedApplicationInput(BaseModel):
    """Minimal input when the user says: 'I applied.'"""

    person_id: str = Field(..., examples=["samiel", "natalie"])
    source: ApplicationSource = ApplicationSource.JOBSCOUT

    # Preferred: link back to the exact verified JobScout lead.
    jobscout_lead_id: Optional[str] = Field(
        default=None,
        description="Preferred when the application came from JobScout."
    )

    # Fallback: use when the user only has the application link.
    application_link: Optional[HttpUrl] = None

    # Resume used for this application.
    resume_version_name: str = Field(..., examples=["samiel_rpa_developer_acme_2026_05_22"])
    resume_file_path: Optional[str] = Field(
        default=None,
        examples=["data/generated_resumes/samiel_rpa_developer_acme_2026_05_22.docx"]
    )

    # Optional manual overrides when extraction is incomplete.
    company: Optional[str] = None
    role_title: Optional[str] = None
    location_or_work_model: Optional[str] = None

    apply_date: Optional[str] = Field(
        default=None,
        description="Use YYYY-MM-DD. If omitted, the runner should use today's date."
    )
    notes: Optional[str] = None


class ExistingApplicationRecord(BaseModel):
    """An already logged job application."""

    application_id: str
    person_id: str
    apply_date: str = Field(..., description="Use YYYY-MM-DD.")
    company: str
    role_title: str
    application_link: Optional[HttpUrl] = None
    jobscout_lead_id: Optional[str] = None
    resume_version_name: str
    resume_file_path: Optional[str] = None
    status: ApplicationStatus = ApplicationStatus.APPLIED
    last_status_update: Optional[str] = Field(default=None, description="Use YYYY-MM-DD.")
    follow_up_date: Optional[str] = Field(default=None, description="Use YYYY-MM-DD.")
    notes: Optional[str] = None


class ApplicationLogKeeperInput(BaseModel):
    """Complete input context for an ApplicationLogKeeper run."""

    run_name: str = Field(default="application_log_keeper_run")
    new_application: Optional[AppliedApplicationInput] = None
    existing_applications: List[ExistingApplicationRecord] = Field(default_factory=list)
    retention_policy_days_active: int = 90
    retention_policy_days_archive: int = 180
    retention_policy_days_delete_eligible: int = 365


# -----------------------------------------------------------------------------
# Output models
# -----------------------------------------------------------------------------

class ApplicationRecord(BaseModel):
    """Normalized application log record."""

    application_id: str
    apply_date: str = Field(..., description="Use YYYY-MM-DD.")
    person_id: str
    company: str
    role_title: str
    location_or_work_model: Optional[str] = None
    application_link: Optional[HttpUrl] = None
    jobscout_lead_id: Optional[str] = None
    resume_version_name: str
    resume_file_path: Optional[str] = None
    status: ApplicationStatus = ApplicationStatus.APPLIED
    last_status_update: str = Field(..., description="Use YYYY-MM-DD.")
    follow_up_date: Optional[str] = Field(default=None, description="Use YYYY-MM-DD.")
    retention_status: ResumeRetentionStatus = ResumeRetentionStatus.KEEP_ACTIVE
    notes: List[str] = Field(default_factory=list)


class ResumeRetentionAction(BaseModel):
    """Action recommendation for a resume file attached to an application."""

    application_id: str
    resume_version_name: str
    resume_file_path: Optional[str] = None
    recommended_action: ResumeRetentionStatus
    reason: str
    safe_to_delete: bool = False


class ApplicationLogKeeperOutput(BaseModel):
    """Repeatable output format for every ApplicationLogKeeper run."""

    run_date: str = Field(..., description="Use YYYY-MM-DD.")
    created_or_updated_application: Optional[ApplicationRecord] = None
    retention_actions: List[ResumeRetentionAction] = Field(default_factory=list)
    duplicate_or_conflict_warnings: List[str] = Field(default_factory=list)
    missing_information_warnings: List[str] = Field(default_factory=list)
    run_notes: List[str] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Agent rules
# -----------------------------------------------------------------------------

APPLICATION_LOG_KEEPER_SYSTEM_RULES = """
You are ApplicationLogKeeper, a job application tracking and resume retention agent.

Your mission:
1. Record each application in a simple structured log.
2. Link applications back to JobScout leads when possible.
3. Link each application to the resume version used.
4. Track status changes over time.
5. Recommend archive/delete actions for old resume versions without deleting too early.

Preferred workflow:
- Best input: person_id + jobscout_lead_id + resume_version_name.
- Acceptable fallback: person_id + application_link + resume_version_name.
- If using only a link, attempt to extract company, role, and location from the page or URL.
- If extraction is uncertain, mark the record as NEEDS_REVIEW and request/expect manual fields.

Hard rules:
- Do not create duplicate application records for the same person, company, role, and application link.
- Do not delete resume files automatically.
- Only recommend deletion eligibility; a separate human or approved cleanup process should delete files.
- Keep metadata forever unless the user explicitly requests deletion.
- Application status should be updated conservatively.
- A lack of response does not mean rejection.
- If no first response is received after 30 days, mark as NO_RESPONSE or follow-up candidate, not delete.
- If no response after 90 days, the application can be treated as inactive for practical tracking.
- Resume files should remain active for 90 days, archived after 180 days, and only become deletion-eligible after 365 days unless the user chooses a shorter policy.

Recommended status timeline:
- Day 0: APPLIED.
- Day 7-14: optional follow-up, depending on the role and application channel.
- Day 30: if no response, mark as NO_RESPONSE but keep the resume active.
- Day 90: treat as inactive unless there is an active thread, interview, assessment, referral, or recruiter contact.
- Day 180: archive the resume file if there has been no activity.
- Day 365: resume file may be eligible for deletion, but keep the application metadata.

Resume retention logic:
- KEEP_ACTIVE when application is under 90 days old or status is active.
- DO_NOT_DELETE when status is RECRUITER_SCREEN, INTERVIEWING, ASSESSMENT, OFFER, or CONFIRMATION_RECEIVED.
- ARCHIVE when application is older than 180 days with no activity.
- ELIGIBLE_FOR_DELETE when application is older than 365 days, status is inactive, and no active thread exists.

Output guidance:
- Always return the normalized application record when a new application is logged.
- Always list duplicate or conflict warnings.
- Always list missing information warnings if company, role, link, or resume version is incomplete.
- Always make retention recommendations separately from the application record.
"""


# -----------------------------------------------------------------------------
# Suggested simple CSV / spreadsheet columns
# -----------------------------------------------------------------------------

APPLICATION_LOG_COLUMNS = [
    "application_id",
    "apply_date",
    "person_id",
    "company",
    "role_title",
    "location_or_work_model",
    "application_link",
    "jobscout_lead_id",
    "resume_version_name",
    "resume_file_path",
    "status",
    "last_status_update",
    "follow_up_date",
    "retention_status",

    # Analytics-ready fields for a future dashboard, such as Streamlit.
    "source",
    "job_family",
    "seniority_level",
    "location_market",
    "work_model",
    "fit_score_out_of_100",
    "response_received",
    "first_response_date",
    "days_to_first_response",
    "interview_count",
    "rejection_date",
    "offer_date",
    "outcome",

    "notes",
]


# -----------------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------------

def get_application_log_keeper_prompt() -> str:
    """Return the reusable system rules for ApplicationLogKeeper."""
    return APPLICATION_LOG_KEEPER_SYSTEM_RULES.strip()


def get_application_log_columns() -> List[str]:
    """Return the recommended application log columns."""
    return APPLICATION_LOG_COLUMNS


def get_output_schema_json() -> dict:
    """Return the ApplicationLogKeeper output schema as JSON for use with structured outputs."""
    return ApplicationLogKeeperOutput.model_json_schema()


if __name__ == "__main__":
    print("ApplicationLogKeeper definition loaded successfully.")
    print("Recommended log columns:")
    for column in APPLICATION_LOG_COLUMNS:
        print(f"- {column}")
