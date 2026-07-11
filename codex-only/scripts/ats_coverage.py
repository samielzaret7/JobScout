#!/usr/bin/env python3
"""
ats_coverage.py - measure how well a tailored resume covers a job description's keywords.

Makes the style guide's ">= 70% match" target measurable on every run, for free
(no AI model). ResumeTailor saves the JD text next to the resume and runs:

    python scripts/ats_coverage.py <jd.txt> <resume.docx|resume.txt>

Output: coverage %, matched terms, missing terms. The coverage % goes in the
"ATS Coverage" column of resumes/resume_index.md. Aim >= 70%; 80%+ is strong.
Missing terms are candidates to add ONLY if truthful per the experience bank.

Reading .docx requires python-docx:  pip install python-docx
"""
import re
import sys

# Multi-word entries are matched as substrings; single words as whole tokens.
LEXICON = """
python java javascript typescript sql nosql c# golang ruby php scala kotlin swift bash powershell vba html css
fastapi flask django spring react angular vue node.js express pandas numpy pytest selenium playwright appium cypress postman
rest soap api apis graphql json xml oauth jwt sso saml webhook webhooks sdk microservices
automation rpa etl elt pipeline pipelines integration integrations scraping orchestration workflow workflows
docker kubernetes aws azure gcp terraform jenkins linux git github gitlab airflow spark kafka snowflake databricks
postgresql mysql mongodb redis sqlite oracle dynamodb elasticsearch
qa testing regression debugging validation monitoring observability logging alerting reliability
tableau dashboards reporting analytics visualization
agile scrum jira kanban documentation stakeholder stakeholders compliance security
machine learning llm llms ai prompt engineering
""".split()
PHRASES = [
    "power bi", "sql server", "rest api", "rest apis", "soap api", "data pipeline", "data pipelines",
    "ci/cd", "continuous integration", "continuous delivery", "unit testing", "integration testing",
    "end-to-end", "test automation", "qa automation", "data integrity", "data validation",
    "version control", "code review", "root cause", "data engineering", "business intelligence",
    "machine learning", "natural language", "google apps script", "data analysis", "web scraping",
    "internal tools", "business rules", "requirements gathering", "process automation",
    "workflow automation", "production support", "automation anywhere", "google cloud",
    "object-oriented", "data structures", "test plans", "user acceptance",
]


def read_text(path):
    if path.lower().endswith(".docx"):
        try:
            from docx import Document
        except ImportError:
            sys.exit("Reading .docx needs python-docx:  pip install python-docx")
        d = Document(path)
        parts = [p.text for p in d.paragraphs]
        for table in d.tables:
            for row in table.rows:
                for cell in row.cells:
                    parts.append(cell.text)
        return "\n".join(parts)
    return open(path, encoding="utf-8", errors="replace").read()


def tokens(text):
    return set(re.findall(r"[a-z0-9][a-z0-9+#./-]*", text.lower()))


def jd_keywords(jd_raw):
    jd_low = jd_raw.lower()
    toks = tokens(jd_raw)
    found = set()
    for w in LEXICON:
        if w in toks:
            found.add(w)
    for ph in PHRASES:
        if ph in jd_low:
            found.add(ph)
    # acronyms the JD itself capitalizes (OFAC, HIPAA, LMS, CRM, ...)
    for ac in set(re.findall(r"\b[A-Z][A-Z0-9]{1,5}\b", jd_raw)):
        if ac.lower() in toks and ac not in ("THE", "AND", "FOR", "YOU", "OUR", "ARE", "USA", "EST", "PST"):
            found.add(ac.lower())
    return found


def main():
    if len(sys.argv) != 3:
        sys.exit("Usage: python scripts/ats_coverage.py <jd.txt> <resume.docx|resume.txt>")
    jd_raw = read_text(sys.argv[1])
    resume_raw = read_text(sys.argv[2])
    res_low, res_toks = resume_raw.lower(), tokens(resume_raw)

    keys = jd_keywords(jd_raw)
    if not keys:
        sys.exit("No recognizable keywords found in the JD text - is the file the full job description?")

    matched = {k for k in keys if ((" " in k or "/" in k) and k in res_low) or k in res_toks}
    missing = sorted(keys - matched)
    pct = round(100.0 * len(matched) / len(keys))

    print("JD keywords found : %d" % len(keys))
    print("Matched in resume : %d" % len(matched))
    print("ATS coverage      : %d%%  (target >= 70%%; 80%%+ strong)" % pct)
    print("\nMATCHED : " + ", ".join(sorted(matched)))
    print("\nMISSING : " + (", ".join(missing) if missing else "(none)"))
    print("\nAdd missing terms ONLY where truthful per the experience bank - never keyword-stuff.")
    print("Log the %% in the 'ATS Coverage' column of resumes/resume_index.md." % ())


if __name__ == "__main__":
    main()
