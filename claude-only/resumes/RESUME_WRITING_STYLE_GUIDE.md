# Resume Writing Style Guide

The single authoritative guide for **writing, voice, format, and ATS** when tailoring resumes.
It is candidate- and **field-agnostic** — these rules apply whether you're in marketing, operations,
healthcare, research, software, a trade, or anything else. Each person's own voice lives in their experience bank.

## Goal
Connect the employer's needs to real evidence from the candidate's experience without sounding copied,
exaggerated, or mechanically keyword-matched. Keyword coverage matters, but evidence and clarity matter more.

## Preferred voice
Confident but grounded; direct and specific; technical when describing technical work; business-aware
without sounding like marketing; natural rather than over-polished; concise enough for one page; focused
on ownership, implementation, reliability, scale, and measurable outcomes. It should read like an
experienced person clearly explaining what they did — not a model proving every JD phrase is a match.

## The rules that matter most (these are the "AI-written" tells recruiters now catch)
1. **No em dashes in prose** — the #1 tell. Use periods and commas, or split into a second sentence.
2. **Vary action verbs.** Don't start every bullet with "Built". Use Engineered, Developed, Designed,
   Deployed, Automated, Re-architected, Integrated, Delivered, Configured, Led, Managed — chosen to fit the work.
3. **Integrate metrics into the result.** Explain what changed and why it matters; don't list numbers
   side by side. Quantify with whatever fits your field — %, $, time saved, audience/followers, tickets,
   patients, students, accuracy, satisfaction scores, or volume.
   Weak: "12 hrs/week, 3 systems." Better (ops): "Cut order turnaround from 3 days to 1 by standardizing
   fulfillment across a 12-person team." Better (marketing): "Grew Instagram 8K to 41K in a year, lifting
   engagement from 1.9% to 4.6%."
4. **Evidence before claims.** State the real system, integration, volume, or result and let the reader
   infer the skill. Avoid "expert in scalable systems" or forced domain equivalencies.
5. **Natural alignment, not forced equivalence.** Avoid "maps directly," "the through-line is exactly,"
   "perfect fit," "brings together the areas." Name two or three relevant areas and show the connection.
6. **No displacement language.** Don't say "replaced a 3-person team" or "eliminated 2 roles." Reframe as
   reduced cost / time / manual effort, or added capacity.
7. **Mirror JD keywords only where truthful.** Use the JD's exact skill/tool phrases where they genuinely
   describe the candidate. Front-load the most important matched terms in the summary and first bullets.
   Include spelled-out + acronym forms ("Continuous Integration (CI/CD)", "REST / SOAP APIs"). Never stuff.
8. **Preserve qualifiers** ("approximately", "estimated") and distinguish direct savings from avoided costs.
   Never invent a technology, volume, client, or result.

## Structure
- **Header:** a concise specialization line with role-relevant keywords (don't overload it).
- **Opening / "Summary" (or "Why this role"):** ~80–110 words. Explain interest naturally, summarize the
  most relevant experience, establish ownership. Not a cover letter; don't claim a perfect match.
- **Experience:** each item = optional short capability line + a compact bullet/paragraph explaining the
  system or responsibility + a clear outcome (scale, time, cost, accuracy, reliability, client value).
- **Projects / Portfolio:** include 1–2 when the JD values AI agents, automation tooling, or initiative —
  proof-of-work that keyword matching can't fake.
- **Transferable experience:** keep a non-technical role only when it adds evidence the technical roles
  don't (client-facing, implementation, operations). Use plain, role-appropriate language. One line if tight.
- **Skills:** one compact ATS-readable line; include exact JD keywords only where supported.
- **Education:** accurate expected/graduation date; don't carry an old date forward.

## ATS & formatting
- One page unless the user asks otherwise. Single-column, reverse-chronological, **standard headings**
  (Experience, Skills, Education). Single-column parses ~97% of fields vs ~71% for two-column.
- System font (Arial / Calibri / Helvetica), 10–12 pt, text-selectable. No tables, text boxes, images, or
  multi-column layouts for content the ATS must read. Never put contact info only in a header/footer.
- Keep working hyperlinks in the contact line (tel:, mailto:, LinkedIn, portfolio/GitHub).
- Output `.docx` (parses best); also export a text-selectable PDF.
- Optional: run the result through an ATS scanner (or the included `scripts/ats_coverage.py`); aim ≥ 70% (80%+ strong).

## Clone, don't regenerate
Build each resume by **opening the candidate's golden template `.docx` and replacing its content**, so all
formatting (hyperlinks, headings, layout) is inherited. Never regenerate the docx from scratch — you'd lose
the hyperlinks. There is **one template per candidate**; emphasis (SWE/QA vs data vs implementation) comes
from the content you select from the experience bank, not from a different template.

## Before returning a draft — checklist
1. No sentence copies the posting too closely.   2. Every technical/business claim is supported.
3. No repeated "Built" openings.   4. No "maps directly"/"through-line" phrases.   5. Metrics explain what
changed and why.   6. Graduation date is current.   7. Skills line has real keywords, no stuffing.
8. Non-technical roles use context-appropriate language.   9. No em dashes.   10. Fits one page.
