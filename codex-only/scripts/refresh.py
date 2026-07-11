#!/usr/bin/env python3
"""
refresh.py - rebuild all Job Scout views from the .md source of truth.
Run any time (no AI model needed):  python scripts/refresh.py
Optional dependency for the views/html/ copies:  pip install markdown

Outputs each run:
  1. job_runs/consolidated/job_scout_run_DATE.md - one merged file per date
     (deduped combined index by application link + both full model runs).
  2. views/overview.html - curated daily view built from logs/job_pipeline_log.md.
  3. views/html/ - styled standalone copy of every .md log + an index.
The .md files remain the source of truth.
"""
import os, re, glob, shutil, datetime, subprocess, sys
import jsconfig
from collections import OrderedDict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project root (this file lives in scripts/)
OUT = os.path.join(HERE, "views", "html")
RUNS = os.path.join(HERE, "job_runs")
CONS = os.path.join(RUNS, "consolidated")
PIPELINE = os.path.join(HERE, "logs", "job_pipeline_log.md")
APPLOG = os.path.join(HERE, "logs", "job_application_log.md")
CONSOLOG = os.path.join(HERE, "logs", "consolidation_log.md")
SKIP_PERFILE = {"README.md"}
URL_RE = re.compile(r"https?://[^\s)|]+")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")

def first_url(t):
    m = URL_RE.search(t or ""); return m.group(0).rstrip(".,") if m else ""
def norm_url(u):
    u = re.sub(r"^https?://", "", u.lower()).split("#")[0].split("?")[0]; return u.rstrip("/")
def ats_label(url):
    host = re.sub(r"^https?://", "", url).split("/")[0].lower()
    for k, v in {"greenhouse":"Greenhouse","lever.co":"Lever","ashbyhq":"Ashby","myworkdayjobs":"Workday","smartrecruiters":"SmartRecruiters","icims":"iCIMS","dayforcehcm":"Dayforce","workatastartup":"workatastartup","jobscore":"JobScore","cisco":"Cisco"}.items():
        if k in host: return v
    return host.replace("www.", "")[:24] if host else "link"
def is_sep(cells):
    return all(set(c.strip()) <= set("-: ") for c in cells) and any("-" in c for c in cells)

# ---- 1) consolidated dated run files ----
def extract_leads(path):
    leads, cur = [], None
    for line in open(path, encoding="utf-8"):
        s = line.strip()
        h = re.match(r"^#{2,5}\s+(.*)$", s) or re.match(r"^\*\*(.+?)\*\*\s*$", s)
        if h:
            cur = h.group(1).strip().lstrip("0123456789).-# ").strip(" *"); continue
        m = re.match(r"^[-*]?\s*(?:\*\*)?Company(?:\*\*)?\s*[:\-]\s*(.+)$", s, re.I)
        if m: cur = re.sub(r"\*\*", "", m.group(1)).strip()
        if "http" in s:
            u = first_url(s)
            if u: leads.append((cur or "(unlabeled)", u))
    return leads

def build_consolidated():
    if not os.path.isdir(RUNS): return 0
    by_date = {}
    for model in ("claude", "codex"):
        for p in glob.glob(os.path.join(RUNS, model, "*.md")):
            m = DATE_RE.search(os.path.basename(p))
            if m: by_date.setdefault(m.group(1), {})[model] = p
    if not by_date: return 0
    try: os.makedirs(CONS, exist_ok=True)
    except OSError: pass
    written = 0
    for date in sorted(by_date):
        models = by_date[date]; index = OrderedDict()
        for model in ("claude", "codex"):
            if model in models:
                for label, url in extract_leads(models[model]):
                    k = norm_url(url)
                    if k not in index: index[k] = [label, url, set()]
                    index[k][2].add(model)
                    if model == "claude": index[k][0] = label
        both = [v for v in index.values() if v[2] == {"claude", "codex"}]
        c_only = [v for v in index.values() if v[2] == {"claude"}]
        x_only = [v for v in index.values() if v[2] == {"codex"}]
        L = []
        L.append("# Consolidated Job Scout Run - " + date + "\n")
        L.append("Combined daily extraction from the Claude and Codex automations. The cumulative, deduped source of truth is `job_pipeline_log.md`; this file is the per-day combined snapshot.\n")
        L.append("_Models that ran this date: Claude " + ("yes" if "claude" in models else "no") + " | Codex " + ("yes" if "codex" in models else "no") + "._\n")
        L.append("## Combined index - unique roles found " + date + " (deduped by application link)\n")
        L.append("| Found by | Company / Role | Link |"); L.append("|---|---|---|")
        def rows(items, tag):
            for label, url, _ in items:
                L.append("| " + tag + " | " + label.replace("|", "/") + " | " + ats_label(url) + ": " + url + " |")
        rows(both, "Claude + Codex"); rows(c_only, "Claude only"); rows(x_only, "Codex only")
        L.append("")
        L.append("_" + str(len(index)) + " unique roles - " + str(len(both)) + " found by both, " + str(len(c_only)) + " Claude-only, " + str(len(x_only)) + " Codex-only._\n")
        for model in ("claude", "codex"):
            L.append("\n---\n")
            if model in models:
                L.append("## " + model.capitalize() + "'s run (`job_runs/" + model + "/" + os.path.basename(models[model]) + "`)\n")
                L.append(open(models[model], encoding="utf-8").read())
            else:
                L.append("## " + model.capitalize() + "'s run\n\n_(did not run / no file for this date)_\n")
        try:
            open(os.path.join(CONS, "job_scout_run_" + date + ".md"), "w", encoding="utf-8").write("\n".join(L)); written += 1
        except OSError: pass
    return written

# ---- 2) dashboard ----
def parse_pipeline(path):
    out = {f: [] for f in jsconfig.FIRSTS}
    out["codex"] = []
    if not os.path.exists(path): return out
    section, headers = None, None
    for line in open(path, encoding="utf-8"):
        s = line.strip()
        if s.startswith("## "):
            t = s[3:].lower()
            section = jsconfig.section_candidate(t) or ("codex" if "codex-sourced" in t else None)
            headers = None; continue
        if not s.startswith("|"): continue  # skip blank/prose WITHOUT resetting headers
        cells = [c.strip() for c in s.strip("|").split("|")]
        if is_sep(cells): continue
        if "Company" in cells and "Role" in cells: headers = cells; continue
        if section is None or headers is None or len(cells) != len(headers): continue
        row = dict(zip(headers, cells)); row["candidate"] = row.get("Candidate", section if section in jsconfig.FIRSTS else "")
        out[section].append(row)
    return out
def score_of(r):
    m = re.search(r"\d+", r.get("Fit Score", "")); return m.group(0) if m else ""
def status_class(s):
    s = s.lower(); return "b-pending" if "pending" in s else "b-hold" if "hold" in s else "b-verify" if "verify" in s else ""
def latest_block(path):
    if not os.path.exists(path): return ""
    blocks = re.split(r"\n## ", open(path, encoding="utf-8").read())
    dated = [b for b in blocks if re.match(r"\d{4}-\d{2}-\d{2}", b.strip())]
    if not dated: return ""
    body = max(dated, key=lambda b: b.strip()[:10])  # newest date, not file order
    lines = [ln for ln in body.splitlines() if ln.strip().startswith("-")][:6]
    return "<b>" + body.splitlines()[0].strip() + "</b><br>" + "<br>".join(l.strip("- ").strip() for l in lines)
DCSS = "body{margin:0;background:#0f1115;color:#e8ebf0;font:15px/1.5 -apple-system,Segoe UI,Roboto,Arial,sans-serif;padding:28px}@media(prefers-color-scheme:light){body{background:#f6f7f9;color:#1a1d24}}.wrap{max-width:1100px;margin:0 auto}header{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px;border-bottom:1px solid #2a2f3a;padding-bottom:16px;margin-bottom:22px}h1{font-size:22px;margin:0}.sub{color:#9aa3b2;font-size:13px;margin-top:4px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:26px}.stat{background:#171a21;border:1px solid #2a2f3a;border-radius:12px;padding:14px 16px}@media(prefers-color-scheme:light){.stat{background:#fff}}.stat .n{font-size:26px;font-weight:700}.stat .l{color:#9aa3b2;font-size:12px;text-transform:uppercase;margin-top:2px}h2{font-size:16px;margin:26px 0 12px;display:flex;align-items:center;gap:8px}.col2{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:820px){.col2{grid-template-columns:1fr}}.panel{background:#171a21;border:1px solid #2a2f3a;border-radius:12px;overflow:hidden}@media(prefers-color-scheme:light){.panel{background:#fff}}.panel h3{font-size:14px;margin:12px 16px 8px;color:#9aa3b2}.lead{padding:10px 16px;border-top:1px solid #2a2f3a;display:flex;flex-direction:column;gap:4px}.lead .top{display:flex;justify-content:space-between;gap:8px;align-items:baseline}.lead .co{font-weight:600}.lead .ro{color:#9aa3b2;font-size:13px}.lead a{color:#5b8cff;text-decoration:none;font-size:12px;word-break:break-all}.row{display:flex;gap:6px;flex-wrap:wrap;margin-top:2px}.badge{font-size:11px;padding:2px 8px;border-radius:999px;background:#222836;white-space:nowrap}.b-pending{background:rgba(91,140,255,.16);color:#5b8cff}.b-hold{background:rgba(232,178,74,.16);color:#e8b24a}.b-verify{background:rgba(176,106,240,.16);color:#b06af0}.b-time{background:rgba(224,106,106,.16);color:#e06a6a}.score{font-weight:700;font-size:13px}.codexbox{border:1px solid rgba(176,106,240,.35)}.note{color:#9aa3b2;font-size:12px;margin:10px 16px}table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:8px 16px;border-top:1px solid #2a2f3a}th{color:#9aa3b2;font-size:12px;text-transform:uppercase}footer{color:#9aa3b2;font-size:12px;margin-top:30px;border-top:1px solid #2a2f3a;padding-top:14px}.dot{width:8px;height:8px;border-radius:50%;display:inline-block}input{background:#1d212b;border:1px solid #2a2f3a;color:#e8ebf0;border-radius:8px;padding:8px 12px;font-size:13px}"
ACTIVE = ("pending apply", "hold")
def card(r):
    url = first_url(r.get("Link", "")); st = r.get("Status", ""); nt = r.get("User Notes", "")
    ts = ("⚠" in nt) or ("time-sensitive" in nt.lower())
    b = ("<span class='badge b-time'>&#9888; time-sensitive</span>" if ts else "") + "<span class='badge " + status_class(st) + "'>" + st + "</span>"
    if r.get("Fit Tier"): b += "<span class='badge'>" + r["Fit Tier"] + "</span>"
    sc = score_of(r); lk = ("<a href='" + url + "'>" + ats_label(url) + " &nearr;</a>") if url else ""
    return "<div class='lead'><div class='top'><span class='co'>" + r.get("Company","") + "</span>" + (("<span class='score'>"+sc+"</span>") if sc else "") + "</div><div class='ro'>" + r.get("Role","") + ((" &middot; "+r.get("Location","")) if r.get("Location") else "") + "</div><div class='row'>" + b + "</div>" + lk + "</div>"
def build_dashboard():
    data = parse_pipeline(PIPELINE); today = str(datetime.date.today())
    def act(rows): return [r for r in rows if any(a in r.get("Status","").lower() for a in ACTIVE)]
    per_cand = {f: act(data[f]) for f in jsconfig.FIRSTS}
    all_active = [r for rows in per_cand.values() for r in rows]
    codex = data["codex"]
    n_apps = 0
    if os.path.exists(APPLOG):
        for ln in open(APPLOG, encoding="utf-8"):
            if ln.startswith("|") and "Date Applied" not in ln and not is_sep(ln.strip("|\n").split("|")): n_apps += 1
    n_time = sum(1 for r in all_active if "⚠" in r.get("User Notes","") or "time-sensitive" in r.get("User Notes","").lower())
    panels = ""
    for full, first in zip(jsconfig.CANDIDATES, jsconfig.FIRSTS):
        body = "".join(card(r) for r in per_cand[first]) or "<div class='note'>No active %s leads.</div>" % first
        panels += "<div class=panel><h3>" + full + "</h3>" + body + "</div>"
    cr = ""
    for r in codex:
        u = first_url(r.get("Link",""))
        cr += "<tr><td>"+r.get("candidate","")+"</td><td>"+r.get("Company","")+"</td><td>"+r.get("Role","")+"</td><td>"+r.get("Fit Tier","").replace("Tier ","")+"</td><td>"+(r.get("Comp","") or "&mdash;")+"</td><td>"+(("<a href='"+u+"'>"+ats_label(u)+" &nearr;</a>") if u else "&mdash;")+"</td></tr>"
    ctbl = ("<table><thead><tr><th>Candidate</th><th>Company</th><th>Role</th><th>Tier</th><th>Comp</th><th>Link</th></tr></thead><tbody>"+cr+"</tbody></table>") if codex else "<div class='note'>No Codex net-new leads pending.</div>"
    summ = latest_block(CONSOLOG) or "See consolidation_log.md."
    H = "<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Job Scout Dashboard - "+today+"</title><style>"+DCSS+"</style></head><body><div class=wrap>"
    H += "<header><div><h1>Job Scout - Daily Dashboard</h1><div class=sub>Generated "+today+" &middot; built from job_pipeline_log.md &middot; the .md files remain the source of truth</div></div><input placeholder='Filter leads...' oninput='filt(this.value)'></header>"
    H += "<div class=cards><div class=stat><div class=n>"+str(len(all_active))+"</div><div class=l>Active pipeline</div></div><div class=stat><div class=n>"+str(len(codex))+"</div><div class=l>Codex net-new</div></div><div class=stat><div class=n>"+str(n_apps)+"</div><div class=l>Applications logged</div></div><div class=stat><div class=n style='color:#e06a6a'>"+str(n_time)+"</div><div class=l>Time-sensitive</div></div></div>"
    H += "<h2><span class=dot style='background:#5b8cff'></span> Active pipeline - ready to act on</h2><div class=col2>"+panels+"</div>"
    H += "<h2><span class=dot style='background:#b06af0'></span> Codex net-new - re-verify before applying</h2><div class='panel codexbox'><div class=note>Leads Codex surfaced that Claude never had. Re-verify each link before applying - postings expire fast.</div>"+ctbl+"</div>"
    H += "<h2><span class=dot style='background:#36c08a'></span> Latest consolidation</h2><div class=panel><div class=note>"+summ+"</div></div>"
    H += "<footer>Static snapshot, rebuilt by refresh.py. To update: run the script again (no AI model needed) or ask Claude/Codex to 'refresh the dashboard.'</footer>"
    H += "<script>function filt(v){v=v.toLowerCase();document.querySelectorAll('.lead').forEach(function(e){e.style.display=e.textContent.toLowerCase().includes(v)?'':'none'});document.querySelectorAll('tbody tr').forEach(function(e){e.style.display=e.textContent.toLowerCase().includes(v)?'':'none'})}</script></div></body></html>"
    os.makedirs(os.path.join(HERE, "views"), exist_ok=True)
    open(os.path.join(HERE, "views", "overview.html"), "w", encoding="utf-8").write(H)
    return len(all_active), len(codex)

# ---- 3) per-file html ----
PCSS = "body{margin:0;background:#0f1115;color:#e8ebf0;font:15px/1.6 -apple-system,Segoe UI,Roboto,Arial,sans-serif}@media(prefers-color-scheme:light){body{background:#f6f7f9;color:#1a1d24}}.wrap{max-width:1000px;margin:0 auto;padding:32px 24px}a{color:#5b8cff;word-break:break-word}h1,h2{border-bottom:1px solid #2a2f3a;padding-bottom:.2em}table{border-collapse:collapse;width:100%;font-size:13.5px;display:block;overflow:auto}th,td{border:1px solid #2a2f3a;padding:7px 10px;text-align:left;vertical-align:top}.nav{font-size:13px;color:#9aa3b2;margin-bottom:18px}.foot{margin-top:40px;border-top:1px solid #2a2f3a;padding-top:14px;color:#9aa3b2;font-size:12px}"
def ppage(title, body, back=True):
    nav = "<div class=nav><a href=index.html>&larr; index</a></div>" if back else ""
    return "<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>"+title+"</title><style>"+PCSS+"</style></head><body><div class=wrap>"+nav+body+"<div class=foot>Generated "+str(datetime.date.today())+" from "+title+"</div></div></body></html>"
def oname(path):
    stem = os.path.splitext(os.path.basename(path))[0]; par = os.path.basename(os.path.dirname(path))
    return stem+"__"+par+".html" if par in ("claude","codex","consolidated") else stem+".html"
def build_perfile():
    try: import markdown
    except ImportError: print("(skip views/html/: pip install markdown)"); return 0
    try:
        if os.path.isdir(OUT): shutil.rmtree(OUT)
    except OSError: pass
    try: os.makedirs(OUT, exist_ok=True)
    except OSError: pass
    md = markdown.Markdown(extensions=["tables","fenced_code","sane_lists"])
    targets = (sorted(glob.glob(os.path.join(HERE,"*.md")))
               + sorted(glob.glob(os.path.join(HERE,"context","*.md")))
               + sorted(glob.glob(os.path.join(HERE,"logs","*.md")))
               + sorted(glob.glob(os.path.join(RUNS,"*","*.md"))))
    made = []
    for p in targets:
        if os.path.basename(p) in SKIP_PERFILE: continue
        md.reset(); body = md.convert(open(p, encoding="utf-8").read())
        try:
            open(os.path.join(OUT, oname(p)), "w", encoding="utf-8").write(ppage(os.path.basename(p), body)); made.append(oname(p))
        except OSError: pass
    items = "".join("<li><a href='"+n+"'>"+n[:-5]+"</a></li>" for n in sorted(set(made)))
    try: open(os.path.join(OUT,"index.html"),"w",encoding="utf-8").write(ppage("Job Scout - formatted logs","<h1>Job Scout - formatted logs</h1><ul>"+items+"</ul>",False))
    except OSError: pass
    return len(made)

def main():
    # Prune resolved pipeline rows + rotate old signal weeks first (idempotent),
    # so the rebuilt views reflect the active-only files the agents read.
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "scripts", "archive_logs.py")], check=False)
    except Exception as e:
        print("archive_logs skipped:", e)
    c = build_consolidated(); a, x = build_dashboard(); f = build_perfile()
    print("consolidated dated files:", c); print("views/overview.html:", a, "active,", x, "codex net-new"); print("views/html/ copies:", f)
    # Sweep LibreOffice scratch (lu*.tmp / .~lock.*#) left in resumes/generated/.
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "scripts", "clean_generated.py")], check=False)
    except Exception as e:
        print("clean_generated skipped:", e)

if __name__ == "__main__":
    main()
