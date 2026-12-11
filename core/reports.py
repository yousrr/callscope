"""Build exports from a saved call. Escape user text in the HTML report."""

import csv
import html
import io
import json

from core.i18n import translator, speaker_name
from core.metrics import clock


def transcript_rows(call, language="en", original=False):
    t = translator(language)
    review = call.get("review") or {}
    roles, edits = review.get("roles", {}), review.get("edits", {})
    return [{t("start_time"): clock(segment["start"]),
             t("end_time"): clock(segment["end"]),
             t("speaker"): speaker_name(segment["speaker"], roles, t),
             t("text"): segment["text"] if original else edits.get(str(i), segment["text"])}
            for i, segment in enumerate(call["result"]["segments"])]


def csv_bytes(rows, columns=None):
    stream = io.StringIO(newline="")
    fields = columns or (list(rows[0]) if rows else [])
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for row in rows:
        # Avoid spreadsheet formula execution when a transcript starts with =, +, - or @.
        writer.writerow({key: "'" + value if isinstance(value, str) and
                         value.lstrip().startswith(("=", "+", "-", "@")) else value
                         for key, value in row.items()})
    return ("\ufeff" + stream.getvalue()).encode("utf-8")


def transcript_txt(call, language="en"):
    t = translator(language)
    lines = [call["title"], call["created_at"], ""]
    for row in transcript_rows(call, language):
        lines.append(f"[{row[t('start_time')]} → {row[t('end_time')]}] "
                     f"{row[t('speaker')]}: {row[t('text')]}")
    return "\n".join(lines).encode("utf-8")


def full_json(call):
    export = {key: call[key] for key in ("id", "title", "source_name", "created_at",
              "journal_date", "options", "result", "review")}
    return json.dumps(export, ensure_ascii=False, indent=2).encode("utf-8")


def gaps_csv(call, language="en"):
    t = translator(language)
    kinds = {"internal": t("internal"), "leading": t("gap_leading"),
             "trailing": t("gap_trailing"), "whole_recording": t("whole_recording")}
    rows = [{t("start_time"): clock(g["start"]), t("end_time"): clock(g["end"]),
             t("seconds"): round(g["duration"], 3), t("kind"): kinds[g["kind"]]}
            for g in call["result"]["metrics"]["gaps"]]
    return csv_bytes(rows, [t(k) for k in ("start_time", "end_time", "seconds", "kind")])


def printable_html(call, language="en"):
    t, esc = translator(language), html.escape
    metrics = call["result"]["metrics"]
    values = [(t("duration"), clock(metrics["duration"])),
              (t("speech"), f"{clock(metrics['speech_seconds'])} ({metrics['speech_percent']:.1f}%)"),
              (t("non_speech"), clock(metrics["non_speech_seconds"])),
              (t("pauses"), str(metrics["pause_count"])),
              (t("longest_pause"), f"{metrics['longest_pause']:.2f} s"),
              (t("overlap"), f"{metrics['overlap_seconds']:.2f} s")]
    roles = (call.get("review") or {}).get("roles", {})
    values += [(speaker_name(s, roles, t), clock(seconds))
               for s, seconds in metrics["speaker_seconds"].items()]
    cards = "".join(f"<div class='card'><small>{esc(label)}</small><strong>{esc(value)}</strong></div>"
                    for label, value in values)
    rows = "".join("<tr>" + "".join(f"<td>{esc(str(value))}</td>" for value in row.values()) + "</tr>"
                   for row in transcript_rows(call, language))
    headers = "".join(f"<th>{esc(t(key))}</th>" for key in ("start_time", "end_time", "speaker", "text"))
    note = esc((call.get("review") or {}).get("note", ""))
    return f"""<!doctype html><html lang="{language}"><meta charset="utf-8">
<title>Callscope — {esc(call['title'])}</title><style>
body{{font:15px/1.6 'Segoe UI',sans-serif;color:#182633;max-width:1000px;margin:48px auto;padding:0 24px}}
h1{{font-size:32px;line-height:1.2}} .brand{{color:#176e62;font-weight:800;letter-spacing:2px}}
.cards{{display:flex;flex-wrap:wrap;gap:12px;margin:28px 0}} .card{{background:#eef5f2;padding:16px 24px;min-width:140px;border-radius:12px}}
small,strong{{display:block}}strong{{font-size:23px}} .muted{{color:#687580}}
table{{width:100%;border-collapse:collapse}}th,td{{padding:10px;text-align:left;border-bottom:1px solid #dde5e2;vertical-align:top}}
td:last-child{{white-space:pre-wrap}} th{{color:#176e62}}@media print{{body{{margin:0}}tr{{break-inside:avoid}}}}
</style><div class="brand">CALLSCOPE / {esc(t('results').upper())}</div>
<h1>{esc(call['title'])}</h1><p class="muted">{esc(t('date'))}: {esc(call['journal_date'])} · {esc(t('source'))}: {esc(call['source_name'])}</p>
<div class="cards">{cards}</div><p>{esc(t('accuracy_note'))}</p>
<p>{esc(t('pause_threshold'))}: {metrics['pause_threshold']:.2f}</p>
<h2>{esc(t('transcript'))}</h2><table><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table>
<h2>{esc(t('notes'))}</h2><p style="white-space:pre-wrap">{note}</p>
<footer class="muted">{esc(t('prototype'))}</footer></html>""".encode("utf-8")
