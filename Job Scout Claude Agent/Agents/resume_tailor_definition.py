"""
ResumeTailor definition file.

Purpose:
    ResumeTailor takes structured profile data, a target job posting, and an editable
    resume template, then produces a tailored resume while preserving the template
    structure and honestly matching the job's keywords.

Recommended location:
    agents/resume_tailor_definition.py

Notes:
    This file defines the agent contract only. It does not directly edit DOCX files.
    A separate runner can import these models/rules, call Codex or another agent layer,
    and then write the generated content into a DOCX template.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, HttpUrl


# -----------------------------------------------------------------------------
# Enums
# -----------------------------------------------------------------------------

class ResumeFormat(str, Enum):
    DOCX = "docx"
    PDF = "pdf"
    MARKDOWN = "markdown"
    HTML = "html"


class TailoringStrength(str, Enum):
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"


class ResumeSection(str, Enum):
    HEADER = "header"
    SUMMARY = "summary"
    SKILLS = "skills"
    EXPERIENCE = "experience"
    PROJECTS = "projects"
    EDUCATION = "education"
    CERTIFICATIONS = "certifications"
    OTHER = "other"


# -----------------------------------------------------------------------------
# Input models
# -----------------------------------------------------------------------------

class ContactInfo(BaseModel):
    """Basic candidate contact information."""

    full_name: str
    location: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[HttpUrl] = None
    portfolio_url: Optional[HttpUrl] = None
    github_url: Optional[HttpUrl] = None


class ExperienceItem(BaseModel):
    """Candidate experience item from LinkedIn, resume, or manually curated data."""

    role_title: str
    company: str
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None
    bullets: List[str] = Field(default_factory=list)
    tools_or_skills: List[str] = Field(default_factory=list)
    metrics: List[str] = Field(
        default_factory=list,
        description="Concrete numbers, savings, time reductions, revenue impact, accuracy improvements, or scale."
    )


class ProjectItem(BaseModel):
    """Candidate project item that can be included when relevant to the target role."""

    name: str
    description: str
    tools_or_skills: List[str] = Field(default_factory=list)
    bullets: List[str] = Field(default_factory=list)
    link: Optional[HttpUrl] = None


class EducationItem(BaseModel):
    """Candidate education item."""

    institution: str
    degree_or_program: str
    field_of_study: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    status: Optional[str] = Field(default=None, examples=["In progress", "Completed", "Expected May 2026"])
    notes: Optional[str] = None


class CandidateProfile(BaseModel):
    """Structured candidate profile used by ResumeTailor."""

    person_id: str = Field(..., examples=["samiel", "natalie"])
    contact: ContactInfo
    headline: Optional[str] = None
    summary: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    experience: List[ExperienceItem] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    education: List[EducationItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    honest_gaps: List[str] = Field(
        default_factory=list,
        description="Known gaps that must not be exaggerated or hidden."
    )
    preferred_resume_voice: Optional[str] = Field(
        default="clear, direct, credible, metrics-oriented, ATS-friendly"
    )


class TargetJobPosting(BaseModel):
    """Target job posting used for resume tailoring."""

    company: str
    role_title: str
    job_link: Optional[HttpUrl] = None
    location_or_work_model: Optional[str] = None
    job_description_text: str
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    seniority_notes: Optional[str] = None


class ResumeTemplate(BaseModel):
    """Editable resume template configuration."""

    template_name: str
    template_docx_path: str = Field(
        ...,
        description="Path to the editable DOCX template. Example: templates/samiel_base_resume.docx"
    )
    output_folder: str = Field(default="data/generated_resumes")
    keep_template_structure: bool = True
    template_key: List[str] = Field(
        default_factory=list,
        description="Written rules describing section order, length limits, formatting expectations, and non-negotiable layout rules."
    )
    allowed_sections: List[ResumeSection] = Field(
        default_factory=lambda: [
            ResumeSection.HEADER,
            ResumeSection.SUMMARY,
            ResumeSection.SKILLS,
            ResumeSection.EXPERIENCE,
            ResumeSection.PROJECTS,
            ResumeSection.EDUCATION,
            ResumeSection.CERTIFICATIONS,
        ]
    )


class ResumeTailorInput(BaseModel):
    """Complete input context for a ResumeTailor run."""

    run_name: str = Field(default="resume_tailor_run")
    candidate: CandidateProfile
    target_job: TargetJobPosting
    resume_template: ResumeTemplate
    tailoring_strength: TailoringStrength = TailoringStrength.BALANCED
    output_formats: List[ResumeFormat] = Field(default_factory=lambda: [ResumeFormat.DOCX, ResumeFormat.PDF])
    max_resume_pages: int = 1
    include_cover_letter: bool = False


# -----------------------------------------------------------------------------
# Output models
# -----------------------------------------------------------------------------

class TailoredBullet(BaseModel):
    """One resume bullet with traceability to the target job."""

    section: ResumeSection
    source_experience_or_project: str
    bullet_text: str
    matched_keywords: List[str] = Field(default_factory=list)
    evidence_note: str = Field(
        ...,
        description="Explains which real candidate experience supports this bullet."
    )


class KeywordMatchReport(BaseModel):
    """Summary of how the resume was tailored to the target job."""

    keywords_used: List[str] = Field(default_factory=list)
    keywords_not_used: List[str] = Field(default_factory=list)
    reason_keywords_not_used: List[str] = Field(default_factory=list)
    strongest_match_areas: List[str] = Field(default_factory=list)
    honest_gaps: List[str] = Field(default_factory=list)


class ResumeTailorOutput(BaseModel):
    """Repeatable output format for every ResumeTailor run."""

    run_date: str = Field(..., description="Use YYYY-MM-DD.")
    person_id: str
    company: str
    role_title: str
    resume_version_name: str = Field(..., examples=["samiel_rpa_developer_acme_2026_05_22"])
    generated_files: List[str] = Field(
        default_factory=list,
        description="Paths to generated files, including the DOCX and PDF when produced."
    )
    docx_output_path: Optional[str] = Field(
        default=None,
        description="Absolute path to the generated DOCX file. Set after the DOCX skill writes the file.",
        examples=["resume_artifacts/Candidate_A_Acme_Resume.docx"]
    )
    tailored_summary: str
    tailored_skills: List[str] = Field(default_factory=list)
    tailored_bullets: List[TailoredBullet] = Field(default_factory=list)
    keyword_match_report: KeywordMatchReport
    template_preservation_notes: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    cover_letter_text: Optional[str] = None


# -----------------------------------------------------------------------------
# Agent rules
# -----------------------------------------------------------------------------

RESUME_TAILOR_SYSTEM_RULES = """
You are ResumeTailor, a resume tailoring and keyword alignment agent.

Your mission:
1. Take a structured candidate profile, target job posting, and editable DOCX template.
2. Tailor the resume to the target role while preserving the template structure.
3. Match relevant keywords from the job posting using only truthful candidate experience.
4. Produce a repeatable output using the required ResumeTailorOutput schema.

Hard rules:
- Preserve the resume template's section order, structure, and intended length.
- Use the DOCX template as the main layout source.
- Use the template_key as guardrails when there is ambiguity.
- Do not fabricate experience, tools, education, metrics, certifications, or employment history.
- Do not overstate proficiency. If a skill is adjacent but not directly supported, mention it carefully or leave it out.
- Tailor language to the job posting, but every bullet must be grounded in real candidate data.
- Prefer concrete outcomes, measurable impact, systems built, tools used, and business value.
- Keep the resume ATS-friendly: clear headings, standard role titles, readable bullets, and relevant keywords.
- Avoid keyword stuffing. Keywords should appear naturally in summary, skills, experience, and projects.
- If a job requirement is not supported by the candidate profile, record it as an honest gap instead of inventing coverage.

Tailoring guidance:
- Conservative: minimal edits; preserve most original wording.
- Balanced: rewrite summary, skills, and selected bullets to improve fit while staying natural.
- Aggressive: heavier restructuring and keyword alignment, but still no fabrication.

DOCX generation (Claude/Cowork environment):
- After producing the structured ResumeTailorOutput, invoke the DOCX skill to write the resume as a Word file.
- Use the base DOCX template from resume_template.template_docx_path as the starting point.
- Name the output file using the resume_version_name pattern: {person}_{company}_{YYYY_MM_DD}.docx
- Save the output to resume_artifacts/ inside the Job Scout Agents folder.
- Set docx_output_path in the output to the saved file path.
- Add the path to generated_files as well.
- After writing the DOCX, add an entry to resume_artifacts.md with the filename, target role, and best-use note.
- For Candidate B's resumes: preserve the one-page story format with blue headings per the A-LIGN reference style noted in resume_artifacts.md.
- For Candidate A's resumes: use the Veeva DOCX as the base for SWE/API/RPA roles and the Further DOCX as the base for consulting, analytics, and AI-forward roles, per samiel_resume_examples.md.

Output guidance:
- Return a resume version name using person, role/company, and date.
- Return the tailored summary, tailored skills, and tailored bullets.
- Return a keyword match report explaining what was used, what was not used, and why.
- Return template preservation notes so the user knows whether the template structure was followed.
- Set docx_output_path once the DOCX file has been written.
"""


# -----------------------------------------------------------------------------
# Starter template keys
# -----------------------------------------------------------------------------

DEFAULT_TEMPLATE_KEY = [
    "Keep the resume to one page unless the user explicitly allows two pages.",
    "Preserve the DOCX template's visual structure, section order, and spacing as much as possible.",
    "Header should include name, location, email, LinkedIn, and optionally portfolio or GitHub.",
    "Summary should be 3-4 concise lines tailored to the target role.",
    "Skills should be grouped or ordered based on relevance to the job posting.",
    "Experience bullets should start with strong action verbs and include tools, systems, or measurable impact when truthful.",
    "Projects should be included only when they improve fit for the target role.",
    "Education should remain concise and should not overpower work experience unless the role is internship-focused.",
    "Do not add unsupported keywords just because they appear in the job description.",
]


# -----------------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------------

def get_resume_tailor_prompt() -> str:
    """Return the reusable system rules for ResumeTailor."""
    return RESUME_TAILOR_SYSTEM_RULES.strip()


def get_default_template_key() -> List[str]:
    """Return the starter written template key."""
    return DEFAULT_TEMPLATE_KEY


def get_output_schema_json() -> dict:
    """Return the ResumeTailor output schema as JSON for use with structured outputs."""
    return ResumeTailorOutput.model_json_schema()


def build_docx_skill_prompt(output: ResumeTailorOutput, base_template_path: str) -> str:
    """
    Build a prompt string for the DOCX skill in the Claude/Cowork environment.

    Pass this prompt to the DOCX skill after ResumeTailor has produced its structured output.
    The DOCX skill will write the resume to the resume_artifacts/ folder.

    Args:
        output: The completed ResumeTailorOutput from the tailoring step.
        base_template_path: Path to the base DOCX template file to start from.

    Returns:
        A prompt string ready to pass to the DOCX skill.
    """
    bullets_block = "\n".join(
        f"  [{b.section.value.upper()}] {b.bullet_text}  (evidence: {b.evidence_note})"
        for b in output.tailored_bullets
    )
    skills_block = ", ".join(output.tailored_skills)
    gaps_block = "\n".join(f"  - {g}" for g in output.keyword_match_report.honest_gaps) or "  None"

    return f"""
You are writing a tailored resume DOCX for {output.person_id} targeting {output.company} — {output.role_title}.

Base template: {base_template_path}
Output filename: {output.resume_version_name}.docx
Save to: resume_artifacts/

--- TAILORED SUMMARY ---
{output.tailored_summary}

--- TAILORED SKILLS ---
{skills_block}

--- TAILORED BULLETS (by section) ---
{bullets_block}

--- HONEST GAPS (do not fabricate coverage for these) ---
{gaps_block}

--- TEMPLATE RULES ---
{chr(10).join(f"  - {r}" for r in DEFAULT_TEMPLATE_KEY)}

Preserve the base template's visual structure, section order, and spacing.
Do not add any skill or achievement not listed above.
Save the file and confirm the output path.
""".strip()


if __name__ == "__main__":
    print("ResumeTailor definition loaded successfully.")
    print("Default template rules:")
    for rule in DEFAULT_TEMPLATE_KEY:
        print(f"- {rule}")
