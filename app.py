"""The Streamlit interface. AI work runs in a separate local worker."""

import html
import io
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.config import ROOT, prepare_folders
from core.i18n import translator, speaker_name
from core.metrics import clock
from core.models import readiness
from core.pipeline import start_analysis, reconcile_jobs
from core import storage, reports

st.set_page_config(page_title="Callscope · Local call analysis", page_icon="◉", layout="wide")
prepare_folders()
storage.initialize()
st.markdown(f"<style>{(ROOT / 'assets/style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
if "_jump" in st.session_state:
    st.session_state.page = st.session_state.pop("_jump")
st.session_state.setdefault("locale", "en")
st.session_state.setdefault("page", "overview")
st.session_state.setdefault("selected", None)
st.session_state.setdefault("device", "auto")
t = translator(st.session_state.locale)
COLORS = ["#176e62", "#79aabd", "#d6a65d", "#8c80b4", "#a98080", "#829862"]
zone = ZoneInfo("Africa/Casablanca")


def navigate(page, selected=None):
    st.session_state.page = page
    st.session_state.selected = selected


def header(title, subtitle, hero=False):
    tag = f"<div class='hero-tag'>● &nbsp; {html.escape(t('local_badge').upper())}</div>" if hero else ""
    st.markdown(f"<div class='{'hero' if hero else 'page-head'}'>{tag}"
                f"<h1 class='page-title'>{html.escape(title)}</h1>"
                f"<p class='page-subtitle'>{html.escape(subtitle)}</p></div>", unsafe_allow_html=True)


def section(key):
    st.markdown(f"<div class='section-title'>{html.escape(t(key))}</div>", unsafe_allow_html=True)


def cards(items):
    for column, (label, value, sub) in zip(st.columns(len(items)), items):
        with column:
            st.markdown(f"<div class='card'><div class='card-label'>{html.escape(label)}</div>"
                        f"<div class='card-value'>{html.escape(str(value))}</div>"
                        f"<div class='card-sub'>{html.escape(sub)}</div></div>", unsafe_allow_html=True)


def chart_style(figure, height=280):
    figure.update_layout(height=height, margin=dict(l=0,r=5,t=12,b=10),
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                         font=dict(family="Segoe UI, Arial", color="#73818b", size=12),
                         showlegend=False)
    figure.update_xaxes(showgrid=False, zeroline=False)
    figure.update_yaxes(gridcolor="#e7ecea", zeroline=False)
    return figure


def call_list(calls, limit=None):
    for call in calls[:limit] if limit else calls:
        with st.container(border=True):
            left, middle, right = st.columns([6,2,2], vertical_alignment="center")
            with left:
                local = datetime.fromisoformat(call["created_at"]).astimezone(zone)
                st.markdown(f"<div class='call-title'>{html.escape(call['title'])}</div>"
                            f"<div class='call-meta'>{local:%d %b %Y · %H:%M} &nbsp; / &nbsp; "
                            f"{html.escape(call['source_name'])}</div>", unsafe_allow_html=True)
            with middle:
                if call["result"]:
                    st.caption(clock(call["result"]["metrics"]["duration"]))
                st.markdown(f"<span class='badge'>{html.escape(t('stage_' + call['status']))}</span>", unsafe_allow_html=True)
            with right:
                st.button(t("open_call"), key="open_"+call["id"], on_click=navigate,
                          args=("journal",call["id"]), width="stretch")


def overview():
    calls = storage.list_calls()
    complete = [c for c in calls if c["result"] and c["status"] == "complete"]
    duration = sum(c["result"]["metrics"]["duration"] for c in complete)
    speech = sum(c["result"]["metrics"]["speech_seconds"] for c in complete)
    st.markdown(f"<div class='eyebrow'>{t('workspace')} / {t('overview').upper()}</div>", unsafe_allow_html=True)
    header(t("home_title"), t("home_subtitle"), hero=True)
    st.button(t("new_call"), type="primary", on_click=navigate, args=("analyze",))
    st.write("")
    cards([(t("saved_calls"), len(calls), ""), (t("analyzed_calls"), len(complete), ""),
           (t("audio_hours"), f"{duration/3600:.1f}", ""),
           (t("speech_share"), f"{100*speech/duration:.0f}%" if duration else "—", "")])
    if not calls:
        st.markdown(f"<div class='empty'><h3>{t('empty_title')}</h3><p>{t('empty_body')}</p></div>", unsafe_allow_html=True)
    else:
        left, right = st.columns([1.4,1])
        with left:
            section("last_7_days")
            dates = [(datetime.now(zone).date()-timedelta(days=i)).isoformat() for i in range(6,-1,-1)]
            counts = [sum(c["journal_date"] == day for c in calls) for day in dates]
            figure = go.Figure(go.Bar(x=dates,y=counts,marker_color="#176e62",width=0.5,
                                      hovertemplate="%{x}: %{y}<extra></extra>"))
            figure.update_yaxes(dtick=1)
            st.plotly_chart(chart_style(figure,230), width="stretch")
        with right:
            section("recent")
            for call in calls[:3]:
                st.button(call["title"], key="recent_"+call["id"], on_click=navigate,
                          args=("journal",call["id"]), width="stretch")
                st.caption(call["journal_date"] + " · " + t("stage_"+call["status"]))
    section("how_title")
    for column, step in zip(st.columns(3), ("record", "analyze", "review")):
        with column:
            st.markdown(f"<div class='step'><h4>{t('step_'+step)}</h4><p>{t('step_'+step+'_body')}</p></div>", unsafe_allow_html=True)


def analyze():
    header(t("analyze_title"), t("analyze_subtitle"))
    active = [c for c in storage.list_calls() if c["status"] in ("queued", "processing")]
    if active:
        st.info(t("busy"))
        st.button(t("open_call"), on_click=navigate, args=("journal",active[0]["id"]))
    left, right = st.columns([1.65,1], gap="large")
    with left:
        record_tab, upload_tab = st.tabs([t("record_tab"), t("upload_tab")])
        with record_tab:
            st.caption(t("record_help"))
            recording = st.audio_input(t("record_label"), sample_rate=16000, key="recording")
        with upload_tab:
            uploaded = st.file_uploader(t("upload_label"),
                type=["wav","mp3","m4a","flac","ogg","webm","mp4","mpeg","mpga"], key="uploaded")
            st.caption(t("upload_help"))
        # Make the source explicit if both controls contain a recording.
        source = uploaded or recording
        if uploaded is not None and recording is not None:
            chosen = st.radio(t("source"), ["record_tab", "upload_tab"], format_func=t, horizontal=True)
            source = recording if chosen == "record_tab" else uploaded
        if source is not None:
            st.audio(source)
        title = st.text_input(t("title"), placeholder=t("title_placeholder"), max_chars=160)
        date_col, time_col = st.columns(2)
        with date_col:
            call_date = st.date_input(t("call_date"), value=datetime.now(zone).date())
        with time_col:
            call_time = st.time_input(t("call_time"), value=datetime.now(zone).time().replace(second=0,microsecond=0))
        consent = st.checkbox(t("consent"))
    with right:
        with st.container(border=True):
            section("options")
            model = st.selectbox(t("model"), ["turbo","large-v3"],
                                 format_func=lambda x:t("model_turbo" if x=="turbo" else "model_large"))
            language = st.selectbox(t("spoken_language"), ["auto","en","fr","ar"], format_func=lambda x:t("lang_"+x))
            st.caption(t("mixed_help"))
            diarization = st.toggle(t("speaker_analysis"), value=True)
            speakers = st.selectbox(t("speaker_count"), [2,0,1,3,4,5,6],
                                    format_func=lambda x:t("auto") if x==0 else str(x), disabled=not diarization)
            pause = st.slider(t("pause_threshold"), 0.3, 5.0, 1.0, 0.1, help=t("pause_help"))
        ready = readiness()
        available = ready[model] and (ready["speakers"] or not diarization)
        if not available:
            st.warning(t("models_missing"))
        if source is None or not consent:
            st.caption(t("save_first"))
        if st.button(t("start"), type="primary", width="stretch",
                     disabled=source is None or not consent or not available or bool(active)):
            options = {"model":model,"language":language,"diarization":diarization,
                       "speakers":speakers,"pause_threshold":pause,"vad_threshold":0.5,
                       "device":st.session_state.device}
            created = datetime.combine(call_date,call_time,tzinfo=zone).isoformat()
            identifier = storage.add_call(title.strip() or t("untitled_call"), source.name, options, created_at=created)
            folder = storage.call_folder(identifier)
            folder.mkdir()
            extension = Path(source.name).suffix.lower()
            if extension not in {".wav",".mp3",".m4a",".flac",".ogg",".webm",".mp4",".mpeg",".mpga"}:
                extension = ".wav"
            try:
                source.seek(0)
                with (folder / ("source"+extension)).open("wb") as destination:
                    shutil.copyfileobj(source,destination,length=8*1024*1024)
                start_analysis(identifier)
            except OSError:
                storage.set_state(identifier,"failed",0,"failed","audio")
            st.session_state.selected = identifier
            st.session_state._jump = "journal"
            st.rerun()


@st.fragment(run_every="3s")
def progress_panel(identifier):
    reconcile_jobs()
    call = storage.get_call(identifier)
    if call["status"] not in ("queued","processing"):
        st.rerun()
    st.progress(max(0.0,min(1.0,call["progress"])), text=t("stage_"+call["stage"]))
    st.caption(t("background"))


def timeline(call):
    result = call["result"]
    roles = (call.get("review") or {}).get("roles",{})
    figure = go.Figure()
    wave = result["waveform"]
    figure.add_trace(go.Scatter(x=wave["time"],y=[p*.7 for p in wave["peak"]],
        mode="lines",fill="tozeroy",line=dict(color="#b8ccc4",width=1),
        customdata=[[v] for v in wave["time"]], hovertemplate="%{x:.2f}s<extra></extra>"))
    groups = [(t("speech"),result["speech"],"#176e62")]
    speakers = sorted({turn["speaker"] for turn in result["turns"]})
    groups += [(speaker_name(s,roles,t),[turn for turn in result["turns"] if turn["speaker"]==s],COLORS[i%len(COLORS)])
               for i,s in enumerate(speakers)]
    ticks, labels = [0], [""]
    for index,(label,intervals,color) in enumerate(groups,1):
        ticks.append(-index)
        labels.append(label)
        xs,ys,starts = [],[],[]
        for item in intervals:
            xs.extend([item["start"],item["end"],None])
            ys.extend([-index,-index,None])
            starts.extend([[item["start"]],[item["start"]],[None]])
        figure.add_trace(go.Scatter(x=xs,y=ys,mode="lines",line=dict(color=color,width=13),
            customdata=starts,hovertemplate=f"{html.escape(label)}<br>%{{x:.2f}}s<extra></extra>"))
    figure.update_yaxes(tickvals=ticks,ticktext=labels,showgrid=False,fixedrange=True)
    figure.update_xaxes(title=t("seconds"),range=[0,result["metrics"]["duration"]])
    figure.update_layout(clickmode="event+select")
    selection = st.plotly_chart(chart_style(figure,190+len(groups)*26),width="stretch",
        key="timeline_"+call["id"],on_select="rerun",selection_mode="points")
    points = selection.get("selection",{}).get("points",[])
    if points:
        st.session_state["seek_"+call["id"]] = float(points[-1]["x"])


def result_view(call):
    result = call["result"]
    metrics = result["metrics"]
    review = call.get("review") or {}
    roles, edits = review.get("roles",{}), review.get("edits",{})
    if not result["speech"]:
        st.warning(t("no_speech"))
    if result["quality"]["peak"] < .03:
        st.warning(t("quality_low"))
    if result["quality"]["clipped_fraction"] > .01:
        st.warning(t("quality_clip"))
    cards([(t("duration"),clock(metrics["duration"]),""),
           (t("speech_share"),f"{metrics['speech_percent']:.1f}%",clock(metrics["speech_seconds"])),
           (t("pauses"),metrics["pause_count"],f"≥ {metrics['pause_threshold']:.1f} s"),
           (t("longest_pause"),f"{metrics['longest_pause']:.1f} s","")])
    section("timeline")
    st.caption(t("timeline_help"))
    timeline(call)
    audio_path = storage.call_folder(call["id"]) / "analysis.wav"
    st.audio(str(audio_path),start_time=st.session_state.get("seek_"+call["id"],0.0))
    st.caption(t("processed",time=clock(result["processing_seconds"])))
    transcript_tab, detail_tab, review_tab, export_tab = st.tabs([t("transcript"),t("details"),t("review"),t("exports")])
    with transcript_tab:
        search = st.text_input(t("search_transcript"),key="search_"+call["id"])
        original = st.toggle(t("original"),key="original_"+call["id"])
        segments = [(i,s) for i,s in enumerate(result["segments"])
                    if search.casefold() in (s["text"] if original else edits.get(str(i),s["text"])).casefold()]
        page_size = 30
        pages = max(1,(len(segments)+page_size-1)//page_size)
        page_key = "transcript_page_"+call["id"]
        if st.session_state.get(page_key,1) > pages:
            st.session_state[page_key] = 1
        page = st.number_input(t("page_number"),1,pages,1,key=page_key)
        for i,segment in segments[(page-1)*page_size:page*page_size]:
            left,right = st.columns([1,9])
            with left:
                if st.button("▶",key=f"play_{call['id']}_{i}",help=t("play")):
                    st.session_state["seek_"+call["id"]] = segment["start"]
                    st.rerun()
            with right:
                text = segment["text"] if original else edits.get(str(i),segment["text"])
                st.markdown(f"<div class='transcript-row'><span class='badge'>{html.escape(speaker_name(segment['speaker'],roles,t))}</span>"
                    f" &nbsp; <span class='transcript-time'>{clock(segment['start'])} — {clock(segment['end'])}</span>"
                    f"<p>{html.escape(text)}</p></div>",unsafe_allow_html=True)
    with detail_tab:
        st.info(t("accuracy_note"))
        left,right = st.columns(2)
        with left:
            section("speech")
            figure = go.Figure(go.Pie(labels=[t("speech"),t("non_speech")],values=[metrics["speech_seconds"],metrics["non_speech_seconds"]],
                hole=.74,marker=dict(colors=["#176e62","#dfe7e3"]),textinfo="none"))
            figure.update_layout(showlegend=True,legend=dict(orientation="h",y=-.1))
            st.plotly_chart(chart_style(figure,260).update_layout(showlegend=True),width="stretch")
            for label,key in (("non_speech","non_speech_seconds"),("leading","leading_seconds"),("trailing","trailing_seconds"),
                              ("average_pause","average_pause"),("overlap","overlap_seconds"),("unassigned","unassigned_speech_seconds")):
                st.write(f"**{t(label)}** · {metrics[key]:.2f} s")
        with right:
            section("roles_title")
            if metrics["speaker_seconds"]:
                st.dataframe(pd.DataFrame([{t("speaker"):speaker_name(s,roles,t),t("seconds"):round(seconds,2)}
                    for s,seconds in metrics["speaker_seconds"].items()]),hide_index=True,width="stretch")
            else:
                st.caption(t("no_speakers"))
            section("pauses")
            st.caption(t("pause_help"))
            st.dataframe(pd.DataFrame([{t("start_time"):clock(g["start"]),t("end_time"):clock(g["end"]),t("seconds"):round(g["duration"],2)}
                                      for g in metrics["pauses"]],columns=[t("start_time"),t("end_time"),t("seconds")]),hide_index=True,width="stretch")
        with st.expander(t("model_info")):
            st.json({"options":call["options"],"device":result["device"],"versions":result["versions"],"languages":result["languages"]})
    with review_tab:
        section("roles_title")
        st.caption(t("roles_help"))
        st.caption(t("edit_help"))
        selected_line = None
        if result["segments"]:
            selected_line = st.selectbox(t("choose_line"),range(len(result["segments"])),
                format_func=lambda i:clock(result["segments"][i]["start"])+" · "+result["segments"][i]["text"][:80],
                key="edit_line_"+call["id"])
        with st.form("review_"+call["id"]):
            role_values = {}
            for speaker in sorted(metrics["speaker_seconds"]):
                choices = ["speaker","agent","customer"]
                role_values[speaker] = st.selectbox(speaker_name(speaker,{},t),choices,
                    index=choices.index(roles.get(speaker,"speaker")),format_func=t,key="role_"+call["id"]+speaker)
            revised_text = None
            if selected_line is not None:
                source_text=result["segments"][selected_line]["text"]
                st.caption(t("original"))
                st.text(source_text)
                revised_text=st.text_area(t("reviewed"),value=edits.get(str(selected_line),source_text),
                    key=f"edit_text_{call['id']}_{selected_line}_{st.session_state.locale}")
            note = st.text_area(t("note"),value=review.get("note",""),max_chars=10000)
            if st.form_submit_button(t("save_review"),type="primary"):
                corrections = edits.copy()
                if selected_line is not None:
                    if revised_text != result["segments"][selected_line]["text"]:
                        corrections[str(selected_line)]=revised_text
                    else:
                        corrections.pop(str(selected_line),None)
                storage.save_review(call["id"],role_values,corrections,note)
                st.session_state["review_saved"] = True
                st.rerun()
        if st.session_state.pop("review_saved",False):
            st.success(t("review_saved"))
    with export_tab:
        st.caption(t("export_help"))
        name = "callscope_"+call["id"][:8]
        locale = st.session_state.locale
        rows = reports.transcript_rows(call,locale)
        columns = [t(k) for k in ("start_time","end_time","speaker","text")]
        downloads = [("download_txt",reports.transcript_txt(call,locale),"txt","text/plain"),
                     ("download_csv",reports.csv_bytes(rows,columns),"csv","text/csv"),
                     ("download_gaps",reports.gaps_csv(call,locale),"gaps.csv","text/csv"),
                     ("download_json",reports.full_json(call),"json","application/json"),
                     ("download_html",reports.printable_html(call,locale),"html","text/html")]
        for label,data,extension,mime in downloads:
            st.download_button(t(label),data,file_name=f"{name}.{extension}",mime=mime,width="stretch")
        st.caption(t("print_help"))


def call_detail(identifier):
    call = storage.get_call(identifier)
    if not call:
        st.session_state.selected = None
        st.rerun()
    st.button(t("back"),on_click=navigate,args=("journal",))
    header(call["title"],call["journal_date"]+" · "+call["source_name"])
    if call["status"] in ("queued","processing"):
        progress_panel(identifier)
        return
    if call["status"] == "failed":
        st.error(t("error_"+(call["error_code"] or "analysis_failed")))
        cpu = st.checkbox(t("device_cpu"),value=True,key="retry_cpu")
        if st.button(t("retry")):
            with storage.connect() as connection:
                options = call["options"]
                options["device"] = "cpu" if cpu else "auto"
                connection.execute("UPDATE calls SET options=? WHERE id=?",(json.dumps(options),identifier))
            start_analysis(identifier)
            st.rerun()
    elif call["result"]:
        result_view(call)
    else:
        if st.button(t("start")):
            start_analysis(identifier)
            st.rerun()
    with st.expander(t("delete")):
        agree = st.checkbox(t("delete_check"))
        if st.button(t("delete"),disabled=not agree):
            storage.delete_call(identifier)
            st.session_state.selected = None
            st.rerun()


def journal():
    if st.session_state.selected:
        call_detail(st.session_state.selected)
        return
    header(t("journal_title"),t("journal_subtitle"))
    calls = storage.list_calls()
    search = st.text_input(t("search_calls"))
    matching = storage.list_calls(search=search) if search.strip() else calls
    left,right = st.columns([2,1])
    today = datetime.now(zone).date()
    with left:
        dates = st.date_input(t("date_range"),value=(today-timedelta(days=30),today))
    with right:
        status = st.selectbox(t("status"),["all","complete","failed","processing","ready"],
                              format_func=lambda x:t("all") if x=="all" else t("stage_"+x))
    filtered = []
    for call in matching:
        if status != "all" and call["status"] != status:
            continue
        if len(dates)==2 and not dates[0].isoformat() <= call["journal_date"] <= dates[1].isoformat():
            continue
        filtered.append(call)
    if not filtered:
        st.info(t("no_matches") if calls else t("empty_body"))
        return
    totals = []
    for day in sorted({c["journal_date"] for c in filtered},reverse=True):
        daily = [c for c in filtered if c["journal_date"]==day]
        complete = [c for c in daily if c["status"]=="complete"]
        duration = sum(c["result"]["metrics"]["duration"] for c in complete)
        speech = sum(c["result"]["metrics"]["speech_seconds"] for c in complete)
        totals.append({t("date"):day,t("calls"):len(daily),t("analyzed_calls"):len(complete),
                       t("duration"):clock(duration),t("speech_share"):f"{100*speech/duration:.1f}%" if duration else "—"})
    section("daily_totals")
    st.dataframe(pd.DataFrame(totals),hide_index=True,width="stretch")
    for day in sorted({c["journal_date"] for c in filtered},reverse=True):
        st.markdown(f"<div class='section-title'>{day}</div>",unsafe_allow_html=True)
        call_list([c for c in filtered if c["journal_date"]==day])


def settings():
    header(t("settings_title"),t("settings_subtitle"))
    left,right = st.columns(2,gap="large")
    with left:
        section("models_title")
        ready = readiness()
        for label,key in (("Whisper Turbo","turbo"),("Whisper Large V3","large-v3"),("pyannote Community-1","speakers")):
            st.write(f"**{label}** · {t('installed') if ready[key] else t('not_installed')}")
        st.caption(t("token_present") if ready["token"] else t("token_missing"))
        st.write(t("download_command"))
        st.code('.venv\\Scripts\\python.exe download_models.py --whisper turbo',language="powershell")
        st.code('.venv\\Scripts\\python.exe download_models.py --whisper large-v3',language="powershell")
        section("device")
        st.selectbox(t("device"),["auto","cpu"],format_func=lambda x:t("device_"+x),key="device")
        st.caption(t("device_help"))
    with right:
        section("privacy_title")
        st.write(t("privacy_body"))
        st.download_button(t("backup"),storage.backup_database(),file_name="callscope-backup.sqlite3",mime="application/octet-stream")
        st.caption(t("backup_help"))
        section("about_title")
        st.write(t("about_body"))


with st.sidebar:
    st.markdown("<div class='brand'><div class='brand-icon'><i style='height:10px'></i><i style='height:23px'></i>"
                "<i style='height:16px'></i><i style='height:28px'></i><i style='height:11px'></i></div>"
                "<h2>callscope</h2></div>",unsafe_allow_html=True)
    st.markdown(f"<p class='brand-sub'>{t('brand_line')}</p>",unsafe_allow_html=True)
    st.caption(t("workspace"))
    st.radio("Navigation",["overview","analyze","journal","settings"],format_func=t,key="page",label_visibility="collapsed")
    st.divider()
    st.selectbox(t("language"),["en","fr"],format_func=lambda x:"English" if x=="en" else "Français",key="locale")
    # Switching language reruns the page; all labels use the new locale.
    if st.session_state.locale != ("fr" if t("overview")=="Vue d’ensemble" else "en"):
        st.rerun()
    st.markdown(f"<div class='footnote' style='color:#a9c3bb'>● &nbsp; {t('local_badge')}</div>",unsafe_allow_html=True)

reconcile_jobs()
{"overview":overview,"analyze":analyze,"journal":journal,"settings":settings}[st.session_state.page]()
st.markdown(f"<div class='footnote'>{t('prototype')}</div>",unsafe_allow_html=True)
