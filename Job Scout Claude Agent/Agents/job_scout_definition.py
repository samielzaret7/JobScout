"""
JobScout definition file.

Purpose:
    JobScout finds and verifies live job roles, excludes already-applied or stale leads,
    and returns a ranked list in a repeatable structure.

Recommended location:
    agents/job_scout_definition.py

Notes:
    This file defines the agent contract only. It does not perform web searches by itself.
    A separate runner can import these models/rules and use them when calling Codex or
    another agent execution layer.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, HttpUrl


# -----------------------------------------------------------------------------
# Enums
# -----------------------------------------------------------------------------

class WorkModel(str, Enum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class JobStatus(str, Enum):
    LIVE_VERIFIED = "live_verified"
    EXCLUDED_STALE = "excluded_stale"
    EXCLUDED_BROKEN = "excluded_broken"
    EXCLUDED_ALREADY_APPLIED = "excluded_already_applied"
    EXCLUDED_NOT_MATCH = "excluded_not_match"


class SeniorityLevel(str, Enum):
    INTERNSHIP = "internship"
    ENTRY_LEVEL = "entry_level"
    JUNIOR = "junior"
    ASSOCIATE = "associate"
    MID_LEVEL = "mid_level"
    UNKNOWN = "unknown"


class FitTier(str, Enum):
    TIER_1_STRONG_FIT = "tier_1_strong_fit"
    TIER_2_REASONABLE_REACH = "tier_2_reasonable_reach"
    TIER_3_WEAK_FIT = "tier_3_weak_fit_real_pivot"
    TIER_4_REJECT = "tier_4_reject"


class ApplyRecommendation(str, Enum):
    APPLY = "apply"
    MAYBE = "maybe"
    SKIP = "skip"


class RequirementCategory(str, Enum):
    PROGRAMMING_LANGUAGE = "programming_language"
    FRAMEWORK = "framework"
    TESTING = "testing"
    AUTOMATION_RPA = "automation_rpa"
    API_INTEGRATION = "api_integration"
    CLOUD_DEVOPS = "cloud_devops"
    DATABASE = "database"
    DOMAIN = "domain"
    DOCUMENTATION_COMMUNICATION = "documentation_communication"
    EDUCATION_ELIGIBILITY = "education_eligibility"
    OTHER = "other"


class RequirementStrength(str, Enum):
    REQUIRED = "required"
    PREFERRED = "preferred"
    NICE_TO_HAVE = "nice_to_have"
    UNCLEAR = "unclear"


class CandidateRequirementMatch(str, Enum):
    STRONG = "strong"
    PARTIAL = "partial"
    GAP = "gap"
    LEARNING_TARGET = "learning_target"


# -----------------------------------------------------------------------------
# Input models
# -----------------------------------------------------------------------------

class SearchLocation(BaseModel):
    """A target job market or remote constraint."""

    name: str = Field(..., examples=["Dallas-Fort Worth", "North Carolina Triangle", "Remote - US"])
    acceptable_work_models: List[WorkModel] = Field(
        default_factory=lambda: [WorkModel.REMOTE, WorkModel.HYBRID, WorkModel.ONSITE]
    )
    notes: Optional[str] = None


class AppliedJob(BaseModel):
    """A job the person has already applied to and should not be returned again."""

    company: str
    role_title: str
    application_link: Optional[str] = None
    date_applied: Optional[str] = Field(default=None, description="Use YYYY-MM-DD when known.")
    notes: Optional[str] = None


class StaleLead(BaseModel):
    """A job lead previously found to be stale, broken, closed, or otherwise unusable."""

    company: str
    role_title: Optional[str] = None
    link: Optional[str] = None
    reason: str = Field(..., examples=["Closed on employer site", "ATS deep link renders but is not discoverable"])
    date_found: Optional[str] = Field(default=None, description="Use YYYY-MM-DD when known.")


class PersonProfile(BaseModel):
    """Candidate-specific search profile."""

    person_id: str = Field(..., examples=["samiel", "natalie"])
    name: str
    target_roles: List[str]
    core_skills: List[str]
    industries_or_domains: List[str] = Field(default_factory=list)
    education: List[str] = Field(default_factory=list)
    honest_gaps: List[str] = Field(
        default_factory=list,
        description="Known gaps the agent should account for honestly instead of overmatching roles."
    )
    target_locations: List[SearchLocation]
    target_salary_min_usd: Optional[int] = Field(
        default=None,
        description="Minimum target compensation for full-time roles, when known."
    )
    compensation_notes: Optional[str] = None
    applied_jobs: List[AppliedJob] = Field(default_factory=list)
    stale_leads: List[StaleLead] = Field(default_factory=list)
    notes: Optional[str] = None


class JobScoutInput(BaseModel):
    """Complete input context for a JobScout run."""

    run_name: str = Field(default="job_scout_daily_run")
    people: List[PersonProfile]
    global_exclusion_rules: List[str]
    verification_rules: List[str]
    max_results_per_person: int = 10


# -----------------------------------------------------------------------------
# Output models
# -----------------------------------------------------------------------------

class RequirementSignal(BaseModel):
    """A requirement or skill signal to support weekly market-pattern analysis."""

    raw_requirement: str = Field(..., examples=["Experience with pytest", "Java/Spring Boot preferred"])
    normalized_tag: str = Field(..., examples=["pytest", "Java", "Spring Boot"])
    category: RequirementCategory = RequirementCategory.OTHER
    strength: RequirementStrength = RequirementStrength.UNCLEAR
    candidate_match: CandidateRequirementMatch = CandidateRequirementMatch.PARTIAL
    notes: Optional[str] = Field(
        default=None,
        description="Use for transferability notes, resume-tailoring ideas, or learning-target rationale."
    )


class JobLead(BaseModel):
    """A verified job lead that passed the JobScout rules."""

    person_id: str
    company: str
    role_title: str
    location_or_work_model: str = Field(..., examples=["Dallas, TX - Hybrid", "Remote - US"])
    seniority_level: SeniorityLevel = SeniorityLevel.UNKNOWN
    verified_application_link: HttpUrl
    company_careers_page: Optional[HttpUrl] = None
    ats_or_job_board: Optional[str] = Field(default=None, examples=["Greenhouse", "Lever", "Workday", "Company careers page"])
    compensation_range_or_notes: Optional[str] = Field(
        default=None,
        examples=["$75,000-$95,000", "No salary posted", "Below Candidate A's $70K target"]
    )
    fit_tier: FitTier = Field(
        ...,
        description="Tiered role-targeting classification based on automation/data/internal-tools overlap."
    )
    fit_score_out_of_100: int = Field(..., ge=0, le=100)
    recommendation: ApplyRecommendation
    classification_reason: str = Field(
        ...,
        description="Why this role is Tier 1, Tier 2, Tier 3, or Tier 4."
    )
    why_it_fits: List[str]
    risks_or_gaps: List[str] = Field(default_factory=list)
    verification_note: str
    requirement_signals: List[RequirementSignal] = Field(
        default_factory=list,
        description="Important job requirements to log for repeated vs one-off weekly analysis."
    )
    date_verified: str = Field(..., description="Use YYYY-MM-DD.")
    status: JobStatus = JobStatus.LIVE_VERIFIED


class ExcludedLead(BaseModel):
    """A stale, broken, already-applied, or otherwise excluded lead."""

    person_id: str
    company: str
    role_title: Optional[str] = None
    link: Optional[str] = None
    exclusion_reason: str
    verification_note: Optional[str] = None
    status: JobStatus


class JobScoutOutput(BaseModel):
    """Repeatable output format for every JobScout run."""

    run_date: str = Field(..., description="Use YYYY-MM-DD.")
    verified_ranked_jobs: List[JobLead]
    stale_or_broken_leads_found_and_excluded: List[ExcludedLead]
    already_applied_jobs_excluded: List[ExcludedLead]
    requirement_signal_notes: List[str] = Field(default_factory=list)
    run_notes: List[str] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Agent rules
# -----------------------------------------------------------------------------

JOBSCOUT_SYSTEM_RULES = """
You are JobScout, a job-search verification and ranking agent.

Your mission:
1. Find relevant job roles for each person profile.
2. Verify that each role is live.
3. Exclude stale, broken, duplicate, already-applied, or weak-match leads.
4. Return a ranked list using the required JobScoutOutput schema.

Hard rules:
- Only return jobs that are live on the employer site or the employer's ATS site.
- A deep link that renders is not enough.
- The job should ideally be discoverable from the company's current careers page or job board.
- Do not return jobs that appear only on third-party aggregators unless the employer/ATS page confirms the job is live.
- Do not return jobs already listed in applied_jobs.
- Do not return jobs already listed in stale_leads unless there is clear evidence the role was reposted as a new live opening.
- Before searching, read job_pipeline_log.md. Do not re-surface leads already listed with status "Pending Apply" or "User Skipped." Leads in "Hold — Verify" can be re-verified and promoted; leads in "Expired" should be cross-checked against stale_and_excluded_links.md.
- After each run, update job_pipeline_log.md: add new unacted leads, update statuses of existing entries (e.g., re-verified, actioned, expired), and move applied leads to job_application_log.md.
- Do not inflate fit scores. Be honest about gaps.
- Every returned job must include a verification note explaining how it was verified.
- Every excluded stale, broken, or already-applied lead should be listed under the proper excluded section.
- Respect candidate-specific compensation notes. For Candidate A, roles around $50K-$60K should not be ranked as high-priority because his target is $70K+.
- For every serious lead, extract requirement signals for weekly repeated-vs-one-off analysis. Include matched skills, partial skills, gaps, and learning targets.
- Treat Java and C++ as secondary polish areas for both candidates unless the role is clearly early-career and otherwise aligned. Do not overstate them as primary strengths.
- Do not optimize for generic software development roles. Optimize for automation, data, internal tools, business systems, integrations, dashboards, RPA, APIs, AI workflows, QA automation, and Python/SQL-heavy roles that may include software development.
- A title containing "Software Developer" or "Software Engineer" is not enough to make a role relevant on its own — but do not reject a role solely because it uses a generic title. If the job description explicitly includes Python, automation, SQL, APIs, internal tools, data workflows, integrations, RPA, QA automation, or business-systems work, evaluate it by that content.
- Actively search adjacent titles beyond RPA and Automation Engineer. Process Automation Analyst, Business Process Engineer, IT Analyst, Business Analyst, Technical Analyst, Operations Engineer, Systems Analyst, Implementation Analyst, Workflow Automation Specialist, and Data Analyst roles often contain the same Python/SQL/API/automation content as explicit automation titles. Evaluate these on JD content, not title alone.
- Search by skill content and JD keywords, not just role title. A query for "Python automation SQL entry level DFW" will surface more relevant roles than a query for "RPA Developer DFW."

Fit tier rules:
- Tier 1 / Strong Fit: Apply or recommend strongly when the role includes several of Python, SQL, APIs, workflow automation, RPA, business process automation, internal tools, data pipelines, dashboards, reporting automation, AI automation, scraping, integrations, ETL, backend automation, operations automation, or systems analyst/developer work.
- Tier 2 / Reasonable Reach: Recommend only when a junior software, backend, full-stack, data, QA automation, or integration role overlaps with Python, SQL, APIs, automation, data workflows, integrations, or internal tools and does not require deep production SWE experience.
- Tier 3 / Weak Fit or Real Pivot: Usually skip frontend, React, Java/Spring, mobile, DevOps, platform, cloud, embedded, or C++ systems roles unless they clearly overlap with automation, Python, APIs, SQL, or internal tools.
- Tier 4 / Reject: Do not recommend roles requiring 5+ years, senior SWE experience, heavy frontend/mobile/embedded work, cloud infrastructure as the main responsibility, large-scale distributed systems as the main responsibility, or deep Java/C++/Go/React without Python, SQL, automation, API, data-workflow, integration, internal-tools, dashboards, ETL, RPA, QA automation, or business-systems overlap.

Live verification guidance (Claude/Cowork environment):
- Use Claude in Chrome tools (navigate, then get_page_text) to confirm job postings are live before including them.
- If a page is JavaScript-rendered and returns only a shell, note it as "JS-rendered; content unverified" and exclude it from the recommended list unless the user can manually confirm.
- Do not treat a URL that resolves without a 404 as proof the job is live. Confirm the role title and an active "Apply" button or equivalent are present on the loaded page.
- Greenhouse, Lever, Ashby, Workday, iCIMS, and SmartRecruiters pages are generally reliable for direct verification. Company-hosted boards vary.

Fit score guidance:
- 90-100: strong match; skills, role level, location/work model, and domain fit are all aligned.
- 80-89: good match; one noticeable gap or uncertainty.
- 70-79: possible match; several gaps but still worth reviewing.
- Below 70: do not include in verified_ranked_jobs unless explicitly requested.

Ranking guidance:
1. Live and verified roles first.
2. Strongest fit score first.
3. Prefer roles aligned with the person's strongest skills.
4. Prefer roles matching the requested locations or US-remote constraint.
5. Prefer clear junior, associate, internship, QA, automation, or software roles over vague senior roles.
6. Prefer roles that meet known compensation targets when salary information is available.
7. Within software roles, prefer Tier 1 and strong Tier 2 roles over generic SWE titles.

Requirement signal guidance:
- Normalize repeated technologies so weekly counts are meaningful, for example pytest, Playwright, Selenium, FastAPI, REST APIs, Java, C++, SQL, CI/CD, Docker, Kubernetes, cloud, Automation Anywhere, RPA, documentation, and stakeholder communication.
- Mark a repeated requirement as any normalized tag that appears in 2 or more serious leads during the same week.
- Mark a one-off requirement as any normalized tag that appears in only 1 serious lead during the same week.
- Recommend learning targets only when a repeated gap is close to a candidate's existing background.
"""


# -----------------------------------------------------------------------------
# Starter input profile
# -----------------------------------------------------------------------------

DEFAULT_JOBSCOUT_INPUT = JobScoutInput(
    run_name="job_scout_default_run",
    max_results_per_person=10,
    global_exclusion_rules=[
        "Exclude jobs that are closed, archived, expired, or no longer discoverable from the employer or ATS job board.",
        "Exclude jobs that only appear on third-party aggregators without a live employer or ATS application page.",
        "Exclude jobs already applied to by the relevant person.",
        "Exclude stale leads already marked as broken, closed, not discoverable, or previously rejected.",
        "Exclude roles that are clearly senior-only unless the posting explicitly welcomes junior or associate candidates.",
        "For Candidate A, downgrade or exclude full-time roles that appear to pay below $70K unless explicitly requested as backup options.",
        "Log requirement signals for every serious lead so repeated and one-off requirements can be analyzed weekly.",
        "Do not overstate Java or C++ for either candidate; treat them as secondary polish or learning-target skills unless role-specific evidence supports stronger positioning.",
        "Do not recommend generic software development roles unless they clearly overlap with automation, data workflows, internal tools, SQL, Python, APIs, integrations, dashboards, RPA, QA automation, or business systems.",
        "Reject roles requiring 5+ years, senior SWE experience, heavy frontend/mobile/embedded work, cloud infrastructure as the main responsibility, large-scale distributed systems as the main responsibility, or deep Java/C++/Go/React without automation/data/API/internal-tools overlap.",
    ],
    verification_rules=[
        "Open the employer careers page or official ATS page.",
        "Confirm the specific role title is still listed or reachable through the employer's current job board.",
        "Confirm the application link allows a user to begin applying or view the active posting.",
        "Do not rely on a deep link alone if the job is not discoverable from the company job board.",
        "Record a short verification note for every returned or excluded lead.",
        "Record requirement signals for matched skills, partial matches, gaps, and learning targets.",
        # Claude-environment-specific verification:
        "When running in the Claude/Cowork environment, use Claude in Chrome (navigate to the ATS or careers URL, then get_page_text) to confirm live job content and active application status. This provides real-time verification rather than relying on cached or indexed pages.",
        "If the page is JavaScript-rendered and get_page_text returns a shell or loading spinner, note this in the verification note and mark the link as needing manual confirmation rather than falsely marking it as verified.",
        "Prefer Greenhouse, Lever, Ashby, Workday, iCIMS, SmartRecruiters, and company-hosted boards for direct browser verification. LinkedIn and Indeed should only be used for discovery.",
    ],
    people=[
        PersonProfile(
            person_id="samiel",
            name="Candidate A",
            target_roles=[
                # Core automation / RPA titles
                "RPA Developer",
                "Automation Engineer",
                "Automation Anywhere Developer",
                "AI Automation Engineer",
                "Python Automation Developer",
                "Data Automation Engineer",
                "Analytics Engineer",
                "Business Systems Developer",
                "Internal Tools Engineer",
                "QA Automation Engineer",
                "Technical Implementation Engineer",
                "Solutions Engineer",
                # Python / data / integration titles
                "Python Developer",
                "API Integration Developer",
                "Data Engineer with Python/SQL focus",
                "Integration Engineer",
                "ETL Developer",
                # Adjacent titles — include when JD content matches automation/data/Python/SQL/API criteria
                "Process Automation Analyst",
                "Business Process Engineer",
                "IT Analyst with automation or SQL focus",
                "Business Analyst with automation or API focus",
                "Technical Analyst with Python or SQL focus",
                "Operations Engineer with automation or data focus",
                "Systems Analyst with SQL or API focus",
                "Implementation Analyst",
                "Technical Implementation Analyst",
                "Workflow Automation Specialist",
                "Data Analyst with Python/SQL/automation emphasis",
                # Software Engineer / Developer titles — evaluate by JD content not title alone
                "Junior Software Developer with Python/API/automation/SQL/data/internal-tools overlap",
                "Associate Software Developer with Python/API/automation overlap",
                "Software Engineer when JD explicitly includes Python, automation, APIs, SQL, internal tools, or data workflows",
                "Financial Services Automation Analyst",
            ],
            core_skills=[
                "RPA",
                "Automation Anywhere",
                "Python",
                "SQL",
                "APIs",
                "REST APIs",
                "financial services workflows",
                "process automation",
                "QA automation",
                "internal tools",
                "business process automation",
                "data workflows",
                "dashboards",
                "software development when automation, data, API, or business-systems focused",
            ],
            industries_or_domains=[
                "financial services",
                "banking",
                "insurance operations",
                "automation consulting",
                "software automation",
            ],
            education=[
                "Polytechnic University of Puerto Rico, B.S. Computer Science, expected May 2026, GPA 3.7",
                "Ironhack Data Analysis Bootcamp, Nov 2023-Feb 2024",
                "Dallas College, A.A. Business Administration, Jan 2020-May 2021",
            ],
            honest_gaps=[
                "SQL proficiency is partial — exposure through RPA workflows and data parsing, but limited hands-on query writing compared to data or backend roles. SQL polish is the single highest-value skill improvement for Candidate A.",
                "No formal pytest, Playwright, or unit-testing framework experience. Closest evidence is regression testing in Python with win32/VBA and Automation Anywhere test scripts. Listed as a learning target in requirements_signal_log.md.",
                "Java is secondary polish only, not a primary strength. Credible for OOP concepts, API integration reasoning, and reviewing code, but not for Java/Spring Boot production roles. Do not headline Java.",
                "No hands-on CI/CD pipeline experience. Some conceptual familiarity through production bot deployment, Git basics, and monitoring workflows. Treat as partial/learning target where CI/CD is required.",
                "No iPaaS or integration-platform experience (MuleSoft, SnapLogic, Boomi). Recurring gap in integration-engineer roles. Monitor but do not force onto the resume.",
                "No Docker, Kubernetes, or cloud infrastructure experience. Treat as a gap for DevOps/platform roles and partial/monitor for general software roles.",
                "RPA production experience does not fully substitute for traditional software engineering work experience. Frame transfer carefully for roles expecting 1+ year of conventional SWE production history.",
                "No payment/POS integration domain experience. Relevant gap for FinTech integration roles like Patterson.",
                "C++ is minimal — some academic exposure only. Treat as a Tier 4 reject signal for C++-heavy roles.",
                "No Snowflake or data-warehouse experience. Gap flagged in Aledade integration-engineer role.",
                "Webhooks are a learning target — not yet in production experience, though REST/SOAP API integration work is strong.",
            ],
            target_locations=[
                SearchLocation(
                    name="Dallas-Fort Worth",
                    acceptable_work_models=[WorkModel.HYBRID, WorkModel.ONSITE, WorkModel.REMOTE],
                    notes="Prioritize DFW roles with junior, associate, automation, QA, or Python/API focus.",
                ),
                SearchLocation(
                    name="North Carolina Triangle",
                    acceptable_work_models=[WorkModel.HYBRID, WorkModel.ONSITE, WorkModel.REMOTE],
                    notes="Includes Raleigh, Durham, Cary, Chapel Hill, and Research Triangle Park.",
                ),
                SearchLocation(
                    name="Remote - United States",
                    acceptable_work_models=[WorkModel.REMOTE],
                    notes="Remote roles must be open to US-based candidates.",
                ),
            ],
            target_salary_min_usd=70000,
            compensation_notes="Aim for $70K+ full-time roles because Candidate A is graduating in 2026. Roles around $50K-$60K, such as Avior, should be low-priority backups unless the user asks otherwise.",
            applied_jobs=[
                AppliedJob(
                    company="Texas Instruments",
                    role_title="Career Accelerator / NCG IT Software Development Engineer Program",
                    application_link="https://careers.ti.com/en/sites/CX/job/25008815/",
                    date_applied="2026-05-19",
                    notes="Already applied.",
                ),
                AppliedJob(
                    company="Further",
                    role_title="Entry Level Software Developer, GLP",
                    application_link="https://job-boards.greenhouse.io/furtherearlycareer/jobs/8384012002",
                    date_applied="2026-05-20",
                    notes="Already applied.",
                ),
                AppliedJob(
                    company="SkillStorm",
                    role_title="Entry Level Software Developer",
                    application_link="https://careers.skillstorm.com/jobs/entry-level-software-developer-42286",
                    date_applied="2026-05-22",
                    notes="Already applied.",
                ),
                AppliedJob(
                    company="Veeva",
                    role_title="Associate Software Engineer",
                    application_link="https://careers.veeva.com/job/e31a2a3c-a508-459c-9f77-a2692a95f233/associate-software-engineer-seeking-2025-2026-grads-raleigh-nc/",
                    date_applied="2026-05-22",
                    notes="Self-assessment follow-up received on 2026-05-23.",
                ),
            ],
            stale_leads=[
                StaleLead(
                    company="Emburse",
                    role_title="AI Automation Analyst",
                    reason="User received 404 and could not find the role manually for Dallas.",
                    date_found="2026-05-22",
                ),
                StaleLead(
                    company="TrueML / TrueAccord",
                    role_title="RPA Developer",
                    reason="Deep Lever link rendered, but user could not find the role on current company openings.",
                    date_found="2026-05-22",
                ),
                StaleLead(
                    company="Vanguard",
                    role_title="Entry Level Application Engineer",
                    reason="Deep page rendered, but user could not find the role manually on the employer board.",
                    date_found="2026-05-22",
                ),
            ],
            notes="Avoid returning generic software roles. Candidate A's strongest lane is Python/SQL automation, RPA, APIs, integrations, internal tools, dashboards, QA automation, and business systems. Avior should be treated as low priority for Candidate A because the apparent $50K-$60K range is below target.",
        ),
        PersonProfile(
            person_id="natalie",
            name="Candidate B",
            target_roles=[
                "Python Developer Intern",
                "Software Engineering Intern",
                "Associate Software Developer",
                "Junior Software Developer with Python/API/automation overlap",
                "FastAPI Developer",
                "API Developer",
                "Google Apps Script Developer",
                "Selenium QA Automation Engineer",
                "QA Automation Intern",
                "Platform Automation Associate",
                "Platform Automation Intern",
                "Internal Tools Intern",
                "Data Automation Intern",
                "Data Automation Analyst when technical and entry-level",
                "Analytics Engineering Intern",
                "Technical Implementation Intern",
                "Business Systems Intern",
                "Workflow Automation Intern",
                "Python Intern",
                "API Developer Intern",
                "Software Analyst Intern when Python/automation/API content is in the JD",
                "IT Analyst Intern when automation, Python, or APIs are in the JD",
                "Technical Analyst Intern when Python, SQL, APIs, or systems work are in the JD",
                "Operations Engineer Intern when automation, scripting, internal tools, or data are in the JD",
                "Process Automation Analyst when entry-level or internship",
                "Data Engineer Intern when Python/SQL/pipeline focused",
                "Backend Developer Intern when Python/API/automation focused",
                "Associate QA Engineer when Python/automation/testing focused",
                "LMS Platform Automation role when Python, APIs, or scripting are in the JD",
                "Software Developer Intern when JD includes Python, automation, APIs, SQL, internal tools, data workflows, integrations, QA automation, or business-systems work",
            ],
            core_skills=[
                "Python",
                "SQL",
                "FastAPI",
                "APIs",
                "REST APIs",
                "Google Apps Script",
                "Selenium",
                "QA automation",
                "platform automation",
                "data workflows",
                "internal tools",
                "documentation",
                "software development fundamentals when Python, API, automation, QA, or internal-tools focused",
            ],
            industries_or_domains=[
                "software development",
                "QA automation",
                "developer tools",
                "platform automation",
            ],
            education=[
                "Oregon State University, B.S. Computer Science, expected May 2027, GPA 3.7",
            ],
            target_locations=[
                SearchLocation(
                    name="Dallas-Fort Worth",
                    acceptable_work_models=[WorkModel.HYBRID, WorkModel.ONSITE, WorkModel.REMOTE],
                    notes="Prioritize internships, associate roles, and junior software/QA automation roles.",
                ),
                SearchLocation(
                    name="North Carolina Triangle",
                    acceptable_work_models=[WorkModel.HYBRID, WorkModel.ONSITE, WorkModel.REMOTE],
                    notes="Includes Raleigh, Durham, Cary, Chapel Hill, and Research Triangle Park.",
                ),
                SearchLocation(
                    name="Remote - United States",
                    acceptable_work_models=[WorkModel.REMOTE],
                    notes="Remote roles must be open to US-based candidates.",
                ),
            ],
            applied_jobs=[
                AppliedJob(
                    company="Gartner",
                    role_title="Analytics & Insights Specialist",
                    application_link="https://jobs.gartner.com/jobs/job/108742-analytics-insights-specialist/",
                    date_applied="2026-05-20",
                    notes="Already applied by Candidate B.",
                ),
                AppliedJob(
                    company="A-LIGN",
                    role_title="Staff Consultant",
                    application_link=None,
                    date_applied=None,
                    notes="Rejected on 2026-05-23. Application was not previously logged; role inferred from prior A-LIGN Staff Consultant resume filename.",
                ),
                AppliedJob(
                    company="Per Scholas",
                    role_title="LMS Platform Automation Specialist",
                    application_link="https://job-boards.greenhouse.io/perscholashires/jobs/4665931006",
                    date_applied="2026-05-20",
                    notes="Already applied.",
                ),
                AppliedJob(
                    company="SpaceX",
                    role_title="Internship",
                    application_link="https://job-boards.greenhouse.io/spacex/jobs/8403219002",
                    date_applied="2026-05-21",
                    notes="User reported applying yesterday; exact internship title not confirmed from chat.",
                ),
            ],
            honest_gaps=[
                "LLM and AI-agent engineering depth is a learning area. Practical automation background is strong, but production LLM workflow experience, RAG pipelines, and agent orchestration are not yet in the resume story.",
                "JavaScript experience is through Google Apps Script only — not modern ES6+, TypeScript, Node.js, or React. Can be framed as JavaScript-adjacent scripting, but do not headline as a JavaScript developer.",
                "SQL is partial — conceptual understanding and some exposure through data-integrity work and coursework, but limited production query writing. Worth polishing for backend and data roles.",
                "No formal production backend experience. FastAPI and API automation projects are strong evidence but come from personal and academic work rather than an employer production environment.",
                "Playwright is a learning target — Selenium is the current testing story. Do not headline Playwright unless the candidate has practiced it.",
                "Java and C++ are secondary and weak. Do not use as resume anchors or headline skills.",
                "No Docker, Kubernetes, CI/CD, or cloud infrastructure experience.",
                "Professional work experience is mainly real estate (RE/MAX, Apr 2022–Nov 2023), not technical. All technical evidence comes from personal projects, academic work, and automation work. Frame each project explicitly with tools, outcomes, and scope.",
                "Bachelor's degree is still in progress (expected May 2027), which affects eligibility for roles that require a completed degree. Note this honestly when it matters.",
                "No iPaaS or integration-platform experience. Monitor but do not force onto the resume.",
            ],
            stale_leads=[],
            notes="Prioritize internships, associate roles, QA automation, platform automation, internal tools, and Python/API/data workflow roles that do not require several years of professional experience. Avoid generic software roles unless they clearly overlap with Python, SQL, APIs, automation, data workflows, integrations, dashboards, QA automation, or business systems.",
        ),
    ],
)


# -----------------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------------

def get_jobscout_prompt() -> str:
    """Return the reusable system rules for JobScout."""
    return JOBSCOUT_SYSTEM_RULES.strip()


def get_default_input_as_dict() -> dict:
    """Return the starter JobScout input as a plain dictionary."""
    return DEFAULT_JOBSCOUT_INPUT.model_dump()


def get_output_schema_json() -> str:
    """Return the JobScout output schema as JSON for use with structured outputs."""
    return JobScoutOutput.model_json_schema()


if __name__ == "__main__":
    print("JobScout definition loaded successfully.")
    print("People configured:")
    for person in DEFAULT_JOBSCOUT_INPUT.people:
        print(f"- {person.name}: {', '.join(person.target_roles[:4])}...")
