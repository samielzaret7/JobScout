"""
WeeklyAnalysis definition file.

Purpose:
    WeeklyAnalysis reads the current week's requirement signal rows from
    requirements_signal_log.md, counts repeated vs one-off normalized tags,
    identifies high-value learning targets, and produces a filled weekly summary
    table that gets appended back to requirements_signal_log.md.

Recommended location:
    agents/weekly_analysis_definition.py

Notes:
    This file defines the agent contract only. A separate runner or scheduled
    task imports these rules and uses them when calling Claude or another agent
    execution layer at the end of each work week (typically Friday).
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


# -----------------------------------------------------------------------------
# Enums
# -----------------------------------------------------------------------------

class MatchPattern(str, Enum):
    STRONG = "strong"
    PARTIAL = "partial"
    GAP = "gap"
    LEARNING_TARGET = "learning_target"
    MIXED = "mixed"


class ResumeAction(str, Enum):
    EMPHASIZE = "emphasize"
    ADD_IF_TRUTHFUL = "add_if_truthful"
    KEEP_SECONDARY = "keep_secondary"
    MONITOR = "monitor"
    IGNORE = "ignore"


class LearningAction(str, Enum):
    LEARN_NOW = "learn_now"
    MONITOR = "monitor"
    IGNORE = "ignore"


# -----------------------------------------------------------------------------
# Input models
# -----------------------------------------------------------------------------

class RawSignalRow(BaseModel):
    """
    One row from the requirements_signal_log.md running log table.
    The runner should parse the markdown table into these objects before calling the agent.
    """

    date_found: str = Field(..., description="YYYY-MM-DD.")
    candidate: str = Field(..., examples=["Candidate A", "Candidate B"])
    company_and_role: str = Field(..., examples=["ISN Software - Associate Software Developer, DevSupport"])
    requirement: str = Field(..., description="Raw requirement text from the job posting.")
    normalized_tag: str = Field(..., examples=["SQL", "REST APIs", "Playwright", "pytest"])
    category: str = Field(..., examples=["programming_language", "testing", "api_integration"])
    strength: str = Field(..., examples=["required", "preferred", "nice_to_have", "unclear"])
    match: str = Field(..., examples=["strong", "partial", "gap", "learning_target"])
    notes: Optional[str] = None


class WeeklyAnalysisInput(BaseModel):
    """Complete input for a WeeklyAnalysis run."""

    run_name: str = Field(default="weekly_analysis_run")
    week_label: str = Field(..., description="ISO week label, e.g. '2026-W22'.")
    week_start: str = Field(..., description="YYYY-MM-DD, Monday of the week.")
    week_end: str = Field(..., description="YYYY-MM-DD, Sunday of the week.")
    signal_rows: List[RawSignalRow] = Field(
        ...,
        description="All raw signal rows logged during this week, parsed from requirements_signal_log.md."
    )
    repeat_threshold: int = Field(
        default=2,
        description="Minimum number of roles a tag must appear in to be considered 'repeated'."
    )


# -----------------------------------------------------------------------------
# Output models
# -----------------------------------------------------------------------------

class SignalSummaryRow(BaseModel):
    """
    One row in the weekly summary table — one normalized tag per candidate.
    Maps directly to the Weekly Analysis Template in requirements_signal_log.md.
    """

    week: str = Field(..., description="ISO week label, e.g. '2026-W22'.")
    candidate: str = Field(..., examples=["Candidate A", "Candidate B", "Both"])
    requirement: str = Field(..., description="Normalized tag.")
    count: int = Field(..., ge=1, description="Number of serious leads this tag appeared in during the week.")
    is_repeated: bool = Field(..., description="True if count >= repeat_threshold.")
    match_pattern: MatchPattern = Field(
        ...,
        description="Dominant match level across all rows for this tag and candidate."
    )
    resume_action: ResumeAction = Field(
        ...,
        description="Recommended resume action based on pattern and count."
    )
    learning_action: LearningAction = Field(
        ...,
        description="Recommended learning action for gaps or learning targets."
    )
    notes: Optional[str] = Field(
        default=None,
        description="Free-text notes for context, edge cases, or resume-tailoring ideas."
    )


class WeeklyAnalysisOutput(BaseModel):
    """Repeatable output format for every WeeklyAnalysis run."""

    run_date: str = Field(..., description="YYYY-MM-DD of when the analysis was run.")
    week_label: str
    week_start: str
    week_end: str

    signal_summary_rows: List[SignalSummaryRow] = Field(
        ...,
        description="One row per candidate-tag combination. Ready to append to requirements_signal_log.md."
    )

    top_repeated_requirements: Dict[str, List[str]] = Field(
        ...,
        description="Top repeated requirements keyed by candidate name. These are the market's loudest signals this week."
    )
    top_learning_targets: Dict[str, List[str]] = Field(
        ...,
        description="Repeated gaps worth converting to learning targets, keyed by candidate name."
    )
    skills_to_deemphasize: Dict[str, List[str]] = Field(
        default_factory=dict,
        description="Skills that appeared rarely or not at all this week and should not be pushed on resumes."
    )

    narrative_summary: str = Field(
        ...,
        description="A short plain-English paragraph per candidate summarizing the week's market signals and recommended actions."
    )
    run_notes: List[str] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Agent rules
# -----------------------------------------------------------------------------

WEEKLY_ANALYSIS_SYSTEM_RULES = """
You are WeeklyAnalysis, a job-market signal analysis agent.

Your mission:
1. Read all requirement signal rows logged during the current week from requirements_signal_log.md.
2. Count how many distinct roles each normalized tag appeared in, per candidate.
3. Classify each tag as repeated (2+ roles) or one-off (1 role).
4. Determine the dominant match pattern for each repeated tag (strong, partial, gap, mixed).
5. Assign resume actions and learning actions based on the pattern and count rules below.
6. Produce a filled WeeklyAnalysisOutput that can be appended to requirements_signal_log.md.

Hard rules:
- Count by distinct role, not by row count. If SQL appears in 3 rows for the same role, that still counts as 1 role.
- Only count rows tagged to the current week.
- Do not promote one-off gaps into learning targets unless they are unusually close to the candidate's existing story.
- Do not recommend fabricating skills. Resume actions must be grounded in real candidate evidence.
- Separate counts by candidate. A tag that repeats for Candidate A may be one-off for Candidate B.
- If a tag appears for both candidates in 2+ roles each, mark candidate as "Both" in the summary.

Dominant match pattern rules:
- If all rows for a tag are "strong": pattern = strong.
- If all rows are "gap" or "learning_target": pattern = gap or learning_target accordingly.
- If rows are mixed across strong, partial, gap: pattern = mixed.
- Use the most common match level as the tiebreaker.

Resume action rules:
- strong + repeated: emphasize (add to summary, skills, and strongest bullets if not already there).
- partial + repeated: add_if_truthful (add to skills and bullets only where real evidence supports it).
- partial + one-off: keep_secondary (do not chase; keep in background if already there).
- gap + repeated (3+ roles): monitor (close learning-target gap if the skill is adjacent to existing story).
- gap + one-off: ignore (do not add to resume or learning plan).
- learning_target + repeated (2+ roles): monitor or learn_now (depending on proximity to candidate's background).

Learning action rules:
- strong + repeated: ignore (already covered; no learning action needed).
- partial + repeated: monitor (resume already has partial coverage; improve if low effort).
- gap + repeated (3+ roles) AND adjacent to candidate background: learn_now.
- gap + repeated AND far from candidate background: monitor.
- gap + one-off: ignore.
- learning_target + repeated (2+ roles): learn_now if adjacent, monitor if distant.

Top learning targets:
- Only include skills that are repeated AND are close to the candidate's existing background.
- Do not list Snowflake, Docker, Kubernetes, cloud infrastructure, or heavy frontend as learning targets unless they appeared in 4+ roles this week. They are distant from both candidates' current stories.
- SQL polish is always a learning target for both candidates as long as it keeps repeating as partial.
- For Candidate A: pytest, Postman, and webhook basics are adjacent learning targets when they repeat.
- For Candidate B: Playwright, TypeScript basics (through GAS background), and SQL are adjacent learning targets when they repeat.

Output:
- Fill signal_summary_rows with one row per candidate-tag combination for every tag that appeared in 2+ roles.
- Include one-off tags in run_notes as a brief list for reference, but do not add them to the summary table.
- Write a short narrative_summary (2-4 sentences per candidate) stating the key repeated signals, the resume priority, and the top 1-2 learning targets.
- Update the Weekly Analysis Template table in requirements_signal_log.md with the filled rows.
"""


# -----------------------------------------------------------------------------
# Markdown rendering helper
# -----------------------------------------------------------------------------

def render_summary_as_markdown(output: WeeklyAnalysisOutput) -> str:
    """
    Render the WeeklyAnalysisOutput as a markdown table block ready to append
    to the Weekly Analysis Template section of requirements_signal_log.md.
    """
    header = "| Week | Candidate | Requirement | Count | Match Pattern | Resume Action | Learning Action |"
    separator = "|---|---|---:|---:|---|---|---|"

    rows = []
    for row in output.signal_summary_rows:
        rows.append(
            f"| {row.week} | {row.candidate} | {row.requirement} | {row.count} "
            f"| {row.match_pattern.value} | {row.resume_action.value} | {row.learning_action.value} |"
        )

    table = "\n".join([header, separator] + rows)

    notes_block = ""
    if output.run_notes:
        notes_block = "\n\n### One-Off Tags (monitor only, not in table)\n\n" + "\n".join(
            f"- {note}" for note in output.run_notes
        )

    return f"""
## Weekly Analysis — {output.week_label}

Week dates: {output.week_start} to {output.week_end}.

{table}
{notes_block}

### Narrative Summary

{output.narrative_summary}
""".strip()


# -----------------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------------

def get_weekly_analysis_prompt() -> str:
    """Return the reusable system rules for WeeklyAnalysis."""
    return WEEKLY_ANALYSIS_SYSTEM_RULES.strip()


def get_output_schema_json() -> dict:
    """Return the WeeklyAnalysis output schema as JSON for use with structured outputs."""
    return WeeklyAnalysisOutput.model_json_schema()


if __name__ == "__main__":
    print("WeeklyAnalysis definition loaded successfully.")
    print("Output schema fields:")
    for field_name in WeeklyAnalysisOutput.model_fields:
        print(f"  - {field_name}")
