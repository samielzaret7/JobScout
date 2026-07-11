"""Job Scout Tracker - local Streamlit dashboard.
Run:  cd dashboard && streamlit run app.py
"""
import os
import sys
import re
import datetime
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db
import sync

st.set_page_config(page_title="Job Scout Tracker", page_icon="🧭", layout="wide")

STATUS_EMOJI = {
    "New": "🆕", "Applied": "📨", "Interviewing": "🎯", "Rejected": "❌",
    "Offer": "🏆", "No Longer Available": "⛔", "Not Interested": "🚫", "Duplicate": "🔁", "Archived": "🗄️",
}

st.markdown(
    """<style>
    .block-container{padding-top:2rem;padding-bottom:2rem}
    div[data-testid="stMetric"]{background:rgba(127,127,127,.07);border:1px solid rgba(127,127,127,.18);
        border-radius:12px;padding:12px 14px}
    /* heavier, clearer card border */
    div[data-testid="stVerticalBlockBorderWrapper"]{border:1.5px solid rgba(128,128,128,.55) !important;
        border-radius:14px;box-shadow:0 1px 5px rgba(0,0,0,.12)}
    .card-role{font-size:1rem;font-weight:600;margin:-2px 0 2px}
    .chiprow{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 2px}
    .chip{display:inline-block;font-size:12px;padding:3px 10px;border-radius:999px;
        background:rgba(127,127,127,.16);border:1px solid rgba(127,127,127,.30);color:inherit;white-space:nowrap}
    </style>""",
    unsafe_allow_html=True,
)


# ---------- data ----------

def run_sync():
    try:
        sync.main()
        st.session_state["last_sync"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, str(e)


db.init_db()
if "did_initial_sync" not in st.session_state:
    ok, err = run_sync()
    st.session_state["did_initial_sync"] = True
    if not ok:
        st.warning("Initial sync from markdown skipped: " + err)

df = db.load_df()


def canon_candidate(x):
    s = str(x or "").strip().lower()
    for c in db.CANDIDATES:
        if s.startswith(c.lower()):
            return c
    return str(x or "")


if not df.empty:
    df["candidate"] = df["candidate"].map(canon_candidate)


# ---------- sidebar filters ----------

st.sidebar.title("🧭 Job Scout Tracker")
if st.sidebar.button("🔄 Sync from scraper", width="stretch"):
    ok, err = run_sync()
    st.sidebar.success("Synced.") if ok else st.sidebar.error(err)
    df = db.load_df()
if st.session_state.get("last_sync"):
    st.sidebar.caption("Last sync: " + st.session_state["last_sync"])

st.sidebar.divider()
st.sidebar.subheader("Filters")

date_mode = st.sidebar.radio("Date extracted", ["Today", "Last 7 days", "All", "Custom"], index=0)
today = datetime.date.today()
date_lo = date_hi = None
if date_mode == "Today":
    date_lo = date_hi = today.isoformat()
elif date_mode == "Last 7 days":
    date_lo = (today - datetime.timedelta(days=7)).isoformat()
    date_hi = today.isoformat()
elif date_mode == "Custom":
    dr = st.sidebar.date_input("Range", value=(today - datetime.timedelta(days=14), today))
    if isinstance(dr, (list, tuple)) and len(dr) == 2:
        date_lo, date_hi = dr[0].isoformat(), dr[1].isoformat()

def opts(col):
    return sorted([x for x in df[col].dropna().unique().tolist() if str(x).strip()])

cand_sel = st.sidebar.multiselect("Candidate", opts("candidate"))
status_sel = st.sidebar.multiselect("Status", db.STATUSES, default=[s for s in db.STATUSES if s != "Archived"])
company_sel = st.sidebar.multiselect("Company", opts("company"))
platform_sel = st.sidebar.multiselect("Platform", opts("platform"))
mode_sel = st.sidebar.multiselect("Remote / Hybrid / On-site", opts("work_mode"))
search = st.sidebar.text_input("Search title / company / keyword")
url_q = st.sidebar.text_input("Source URL contains")
show_archived = st.sidebar.checkbox("Show archived", value=False)
sort_by = st.sidebar.selectbox("Sort by", ["Newest", "Match score", "Company", "Status"])


# ---------- apply filters ----------

f = df.copy()
# Date with graceful fallback: if "Today" is empty, show the latest extracted day.
if date_mode == "Today" and date_lo is not None and (f["date_extracted"] == date_lo).sum() == 0:
    valid = [d for d in f["date_extracted"].dropna().unique() if re.match(r"^\d{4}-\d{2}-\d{2}$", str(d))]
    if valid:
        date_lo = date_hi = sorted(valid)[-1]
        st.info("No jobs extracted today — showing the latest extraction date: " + str(date_lo))
if date_lo is not None:
    f = f[(f["date_extracted"] >= date_lo) & (f["date_extracted"] <= date_hi)]
if not show_archived:
    f = f[f["archived"] == 0]
if status_sel:
    f = f[f["status"].isin(status_sel)]
if cand_sel:
    f = f[f["candidate"].isin(cand_sel)]
if company_sel:
    f = f[f["company"].isin(company_sel)]
if platform_sel:
    f = f[f["platform"].isin(platform_sel)]
if mode_sel:
    f = f[f["work_mode"].isin(mode_sel)]
if search:
    s = search.lower()
    f = f[f.apply(lambda r: s in (str(r["role_title"]) + str(r["company"]) + str(r["scrape_note"]) + str(r["notes"])).lower(), axis=1)]
if url_q:
    f = f[f["source_url"].fillna("").str.contains(url_q, case=False)]

if sort_by == "Newest":
    f = f.sort_values(["date_extracted", "first_found_at"], ascending=False, na_position="last")
elif sort_by == "Match score":
    f = f.sort_values("match_score", ascending=False, na_position="last")
elif sort_by == "Company":
    f = f.sort_values("company", na_position="last")
elif sort_by == "Status":
    f = f.sort_values("status")


# ---------- metrics base (filter-aware) ----------
# `_base` is scoped by candidate / company / platform / work_mode / search / url / archived
# but NOT by date or status, so the metric cards react to those filters while staying a
# full status breakdown. The date + status filters only control the listed rows (`f`).
_base = df.copy()
if not show_archived:
    _base = _base[_base["archived"] == 0]
if cand_sel:
    _base = _base[_base["candidate"].isin(cand_sel)]
if company_sel:
    _base = _base[_base["company"].isin(company_sel)]
if platform_sel:
    _base = _base[_base["platform"].isin(platform_sel)]
if mode_sel:
    _base = _base[_base["work_mode"].isin(mode_sel)]
if search:
    _s = search.lower()
    _base = _base[_base.apply(lambda r: _s in (str(r["role_title"]) + str(r["company"]) + str(r["scrape_note"]) + str(r["notes"])).lower(), axis=1)]
if url_q:
    _base = _base[_base["source_url"].fillna("").str.contains(url_q, case=False)]


def compute_metrics(d):
    t = datetime.date.today().isoformat()
    sc = d["status_changed_at"].fillna("").astype(str).str[:10]
    return {
        "found_today": int((d["date_extracted"] == t).sum()),
        "applied_today": int(((d["status"] == "Applied") & (sc == t)).sum()),
        "total_applied": int((d["status"] == "Applied").sum()),
        "new_pending": int((d["status"] == "New").sum()),
        "interviewing": int((d["status"] == "Interviewing").sum()),
        "rejections": int((d["status"] == "Rejected").sum()),
        "offers": int((d["status"] == "Offer").sum()),
    }


# ---------- header + metrics ----------

st.title("Job Scout Tracker")
st.caption("Local dashboard over your scraped jobs. Edits save to jobscout.db. Showing %d of %d jobs." % (len(f), len(df)))

m = compute_metrics(_base)
c = st.columns(7)
c[0].metric("Found today", m["found_today"])
c[1].metric("Applied today", m["applied_today"])
c[2].metric("Total applied", m["total_applied"])
c[3].metric("New / pending", m["new_pending"])
c[4].metric("Interviewing", m["interviewing"])
c[5].metric("Rejections", m["rejections"])
c[6].metric("Offers", m["offers"])
st.caption("Metrics reflect the candidate / company / platform / search filters (not the date or status filter).")

st.download_button("⬇️ Export filtered results to CSV",
                   data=f.to_csv(index=False).encode("utf-8"),
                   file_name="jobscout_filtered_%s.csv" % today.isoformat(),
                   mime="text/csv")

tab_grid, tab_cards, tab_config = st.tabs(["📋 Manage (grid)", "🗂️ Cards", "⚙️ Search Config"])


# ---------- grid (bulk edit) ----------

with tab_grid:
    if f.empty:
        st.info("No jobs match the current filters.")
    else:
        cols = ["id", "candidate", "company", "role_title", "status", "match_score",
                "platform", "work_mode", "location", "date_extracted", "source_url", "notes", "archived"]
        view = f[cols].copy()
        view["archived"] = view["archived"].astype(bool)
        view = view.set_index("id")
        edited = st.data_editor(
            view, width="stretch", num_rows="fixed", height=460, key="grid",
            column_config={
                "candidate": st.column_config.TextColumn("Candidate", disabled=True),
                "company": st.column_config.TextColumn("Company", disabled=True),
                "role_title": st.column_config.TextColumn("Role", disabled=True, width="large"),
                "status": st.column_config.SelectboxColumn("Status", options=db.STATUSES, required=True),
                "match_score": st.column_config.NumberColumn("Score", disabled=True),
                "platform": st.column_config.TextColumn("Platform", disabled=True),
                "work_mode": st.column_config.TextColumn("Mode", disabled=True),
                "location": st.column_config.TextColumn("Location", disabled=True),
                "date_extracted": st.column_config.TextColumn("Extracted", disabled=True),
                "source_url": st.column_config.LinkColumn("Link", display_text="open", disabled=True),
                "notes": st.column_config.TextColumn("Notes", width="medium"),
                "archived": st.column_config.CheckboxColumn("Arch."),
            },
        )
        if st.button("💾 Save changes", type="primary"):
            n = 0
            for jid in edited.index:
                o, e = view.loc[jid], edited.loc[jid]
                if e["status"] != o["status"]:
                    db.update_status(int(jid), e["status"]); n += 1
                if (e["notes"] or "") != (o["notes"] or ""):
                    db.update_notes(int(jid), e["notes"] or ""); n += 1
                if bool(e["archived"]) != bool(o["archived"]):
                    db.set_archived(int(jid), bool(e["archived"])); n += 1
            st.success("Saved %d change(s)." % n)
            st.rerun()


# ---------- cards (friendly per-job view) ----------

STATUS_COLORS = {
    "New": "#3b82f6", "Applied": "#10b981", "Interviewing": "#f59e0b",
    "Rejected": "#ef4444", "Offer": "#8b5cf6", "No Longer Available": "#f97316", "Not Interested": "#9ca3af",
    "Duplicate": "#9ca3af", "Archived": "#9ca3af",
}


def chip(text, color=None):
    if color:
        return "<span class='chip' style='background:%s22;border-color:%s66;color:%s'>%s</span>" % (color, color, color, text)
    return "<span class='chip'>%s</span>" % text


with tab_cards:
    if f.empty:
        st.info("No jobs match the current filters.")
    for _, r in f.head(60).iterrows():
        jid = int(r["id"])
        with st.container(border=True):
            left, right = st.columns([7, 3])
            head = "#### " + str(r["company"])
            if r["source_url"]:
                head += " &nbsp;<a href='%s' target='_blank' style='font-size:13px;font-weight:400'>open ↗</a>" % r["source_url"]
            left.markdown(head, unsafe_allow_html=True)
            left.markdown("<div class='card-role'>%s</div>" % str(r["role_title"]), unsafe_allow_html=True)
            chips = [chip("%s %s" % (STATUS_EMOJI.get(r["status"], ""), r["status"]), STATUS_COLORS.get(r["status"]))]
            if r["candidate"]:
                chips.append(chip("\U0001F464 " + str(r["candidate"])))
            if pd.notna(r["match_score"]):
                chips.append(chip("★ " + str(int(r["match_score"])) + " fit"))
            if r["fit_tier"]:
                chips.append(chip(str(r["fit_tier"])))
            if r["platform"] and r["platform"] != "Unknown":
                chips.append(chip(str(r["platform"])))
            if r["work_mode"] and r["work_mode"] != "Unknown":
                chips.append(chip(str(r["work_mode"])))
            if r["location"]:
                chips.append(chip("\U0001F4CD " + str(r["location"])))
            if r["date_extracted"]:
                chips.append(chip("\U0001F5D3 " + str(r["date_extracted"])))
            left.markdown("<div class='chiprow'>" + "".join(chips) + "</div>", unsafe_allow_html=True)
            new_status = right.selectbox("Status", db.STATUSES,
                index=db.STATUSES.index(r["status"]) if r["status"] in db.STATUSES else 0,
                key="st_%d" % jid)
            if right.button("\U0001F4E8 Mark applied", key="ap_%d" % jid, width="stretch"):
                db.update_status(jid, "Applied")
                st.rerun()
            if right.button("\U0001F5C4️ Archive", key="ar_%d" % jid, width="stretch"):
                db.set_archived(jid, True)
                st.rerun()
            _rt_url = r["source_url"] or ""
            _rt = ("Run ResumeTailor for %s for %s %s (%s)." % (r["candidate"], r["company"], r["role_title"], _rt_url)) if _rt_url else ("Run ResumeTailor for %s for %s %s." % (r["candidate"], r["company"], r["role_title"]))
            with st.expander("\U0001F4CB ResumeTailor prompt"):
                st.code(_rt, language=None)
            if r["scrape_note"]:
                with st.expander("\U0001F4DD Scraper notes"):
                    st.write(str(r["scrape_note"]))
            notes = st.text_area("Your notes", value=r["notes"] or "", key="nt_%d" % jid,
                                 height=70, label_visibility="collapsed", placeholder="Your notes…")
            if st.button("\U0001F4BE Save", key="sv_%d" % jid):
                if new_status != r["status"]:
                    db.update_status(jid, new_status)
                if (notes or "") != (r["notes"] or ""):
                    db.update_notes(jid, notes or "")
                st.success("Saved.")
                st.rerun()
            with st.expander("History"):
                st.dataframe(db.history_df(jid), width="stretch", hide_index=True)


# ---------- search config (edit the parameters the automations search with) ----------

SEASON_END = {"spring": (5, 31), "summer": (8, 31), "fall": (12, 31), "winter": (2, 28)}


def term_end(term):
    """Rough end date of a term string like 'Fall 2026' (None if unparseable)."""
    m = re.search(r"(spring|summer|fall|winter)\s*(\d{4})", str(term or "").lower())
    if not m:
        return None
    month, day = SEASON_END[m.group(1)]
    year = int(m.group(2)) + (1 if m.group(1) == "winter" else 0)
    return datetime.date(year, month, day)


with tab_config:
    db.seed_config_if_empty()
    cfg = db.effective_config()
    today_d = datetime.date.today()

    st.caption("These parameters are what Claude and Codex actually search with. Saving regenerates "
               "`context/search_config.md` — the models read that file at the start of every run. "
               "Overrides with an expiry date revert themselves automatically.")

    # rollover / expiry banners
    for cand in db.CANDIDATES:
        t = cfg.get(cand, {}).get("term", ("", None, None))[0]
        te = term_end(t)
        if te and (te - today_d).days < 30:
            st.warning("⏳ **%s's term \"%s\" %s** — time to switch to the next term in the form below."
                       % (cand, t, "ended %s" % te if te < today_d else "ends %s" % te))
    for cand, fields in cfg.items():
        for field, (value, exp, _) in fields.items():
            if exp and value and 0 <= (datetime.date.fromisoformat(exp) - today_d).days <= 7:
                st.info("🗓️ %s override `%s` expires %s: “%s”" % (cand, field, exp, value[:80]))

    def gv(cand, field):
        return cfg.get(cand, {}).get(field, ("", None, None))[0]

    with st.expander("🌐 Global knobs", expanded=False):
        g1, g2, g3 = st.columns(3)
        lead_cap = g1.number_input("New-lead cap per Claude run", 1, 20,
                                   int(gv("global", "lead_cap") or 5))
        shortlist = g2.number_input("Apply-Today shortlist size", 1, 10,
                                    int(gv("global", "shortlist_n") or 3))
        reverify = g3.number_input("Re-Verify By (days after found)", 1, 30,
                                   int(gv("global", "reverify_days") or 7))
        if st.button("💾 Save global"):
            n = 0
            for field, new in (("lead_cap", str(lead_cap)), ("shortlist_n", str(shortlist)),
                               ("reverify_days", str(reverify))):
                if new != gv("global", field):
                    db.set_config("global", field, new)
                    n += 1
            db.regenerate_context_files()
            st.success("Saved %d change(s) and regenerated context/search_config.md." % n)

    for cand in db.CANDIDATES:
        with st.expander("👤 %s" % cand, expanded=True):
            c1, c2 = st.columns(2)
            seeking = c1.text_input("Seeking (role type)", gv(cand, "seeking"), key="cfg_seek_%s" % cand,
                                    help="e.g. Full-time · Internships / co-ops")
            term = c2.text_input("Term / season", gv(cand, "term"), key="cfg_term_%s" % cand,
                                 help="e.g. Fall 2026, Spring 2027 — leave empty for full-time")
            geos = st.text_input("Geographies", gv(cand, "geos"), key="cfg_geo_%s" % cand)
            comp = st.text_input("Compensation rule", gv(cand, "comp_floor"), key="cfg_comp_%s" % cand)
            lanes = st.text_area("Priority lanes (ordered)", gv(cand, "priority_lanes"),
                                 key="cfg_lanes_%s" % cand, height=70)
            depri = st.text_area("De-prioritize", gv(cand, "deprioritize"),
                                 key="cfg_depri_%s" % cand, height=70)
            note = st.text_area("Temporary override note (optional)", gv(cand, "note"),
                                key="cfg_note_%s" % cand, height=70,
                                help="Free-text steering for the next runs. Give it an expiry so it reverts itself.")
            cur_exp = cfg.get(cand, {}).get("note", ("", None, None))[1]
            use_exp = st.checkbox("Override expires", value=bool(cur_exp), key="cfg_useexp_%s" % cand)
            exp_date = None
            if use_exp:
                default_exp = datetime.date.fromisoformat(cur_exp) if cur_exp else today_d + datetime.timedelta(days=14)
                exp_date = st.date_input("Expires on", default_exp, key="cfg_exp_%s" % cand)
            if st.button("💾 Save %s" % cand, key="cfg_save_%s" % cand, type="primary"):
                n = 0
                for field, new in (("seeking", seeking), ("term", term), ("geos", geos),
                                   ("comp_floor", comp), ("priority_lanes", lanes),
                                   ("deprioritize", depri)):
                    if new.strip() != gv(cand, field):
                        db.set_config(cand, field, new.strip())
                        n += 1
                new_exp = exp_date.isoformat() if (use_exp and exp_date) else None
                if note.strip() != gv(cand, "note") or new_exp != cur_exp:
                    db.set_config(cand, "note", note.strip(), new_exp)
                    n += 1
                db.regenerate_context_files()
                st.success("Saved %d change(s) and regenerated context/search_config.md." % n)

    with st.expander("📄 What the models will read (context/search_config.md)"):
        _p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "context", "search_config.md")
        if os.path.exists(_p):
            st.code(open(_p, encoding="utf-8").read(), language="markdown")
        else:
            st.info("Not generated yet — save any section above to create it.")

    with st.expander("🕘 Change history"):
        hist = db.config_history()
        if hist:
            st.dataframe(pd.DataFrame(hist, columns=["Candidate", "Field", "Value", "Expires", "Updated"]),
                         width="stretch", hide_index=True)
        else:
            st.info("No config changes recorded yet.")
