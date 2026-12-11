import json
import sqlite3

import pytest

from core import storage, reports
from core.i18n import TEXT, translator
from core.metrics import calculate_metrics


@pytest.fixture
def saved_call(tmp_path):
    db = tmp_path / "test.sqlite3"
    storage.initialize(db)
    identifier = storage.add_call("Client <script>alert(1)</script>","input.wav",{},db=db,
                                  created_at="2026-01-03T23:30:00+00:00")
    result = {"metrics":calculate_metrics(5,[{"start":1,"end":4}]),
              "turns":[{"start":1,"end":4,"speaker":"SPEAKER_00"}],
              "segments":[{"start":1,"end":4,"speaker":"SPEAKER_00","text":"=Hello <b>world</b>"}]}
    storage.finish_call(identifier,result,db=db)
    return db,identifier,result


def test_review_preserves_original_result_and_survives_reopening(saved_call):
    db,identifier,result = saved_call
    storage.save_review(identifier,{"SPEAKER_00":"agent"},{"0":"Corrected text"},"A note",db=db)
    call = storage.get_call(identifier,db=db)
    assert call["result"] == result
    assert call["review"]["edits"]["0"] == "Corrected text"
    assert reports.transcript_rows(call)[0]["Text"] == "Corrected text"
    assert reports.transcript_rows(call,original=True)[0]["Text"].startswith("=Hello")


def test_journal_date_uses_casablanca_timezone(saved_call):
    db,identifier,_ = saved_call
    assert storage.get_call(identifier,db=db)["journal_date"] == "2026-01-04"


def test_sql_parameters_accept_titles_without_executing_sql(saved_call):
    db,_,_ = saved_call
    storage.add_call("'); DROP TABLE calls;--","audio.wav",{},db=db)
    assert len(storage.list_calls(db)) == 2


def test_journal_search_finds_original_and_reviewed_text(saved_call):
    db,identifier,_ = saved_call
    assert len(storage.list_calls(db,search="WORLD"))==1
    storage.save_review(identifier,{},{"0":"Vérification française"},db=db)
    assert len(storage.list_calls(db,search="VÉRIFICATION"))==1
    assert storage.list_calls(db,search="not in the transcript")==[]
    summary=storage.list_calls(db)[0]
    assert set(summary["result"])=={"metrics"}


def test_exports_escape_html_and_spreadsheet_formulas(saved_call):
    db,identifier,_ = saved_call
    call = storage.get_call(identifier,db=db)
    report = reports.printable_html(call).decode()
    assert "<script>" not in report
    assert "&lt;script&gt;" in report
    assert "<b>world</b>" not in report
    csv = reports.csv_bytes(reports.transcript_rows(call)).decode("utf-8-sig")
    assert "'=Hello" in csv


def test_french_exports_and_machine_json(saved_call):
    db,identifier,_ = saved_call
    call = storage.get_call(identifier,db=db)
    assert "Début" in reports.transcript_rows(call,"fr")[0]
    assert 'lang="fr"' in reports.printable_html(call,"fr").decode()
    assert json.loads(reports.full_json(call))["result"] == call["result"]


def test_backup_is_a_valid_database(saved_call,tmp_path):
    db,identifier,_ = saved_call
    path = tmp_path / "backup.sqlite3"
    path.write_bytes(storage.backup_database(db))
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT id FROM calls").fetchone()[0] == identifier


def test_unknown_speaker_review_is_rejected(saved_call):
    db,identifier,_ = saved_call
    with pytest.raises(ValueError):
        storage.save_review(identifier,{"not-a-speaker":"agent"},{},db=db)


def test_call_folder_cannot_escape_the_calls_directory():
    with pytest.raises(ValueError):
        storage.call_folder("../"*12)


def test_all_labels_have_both_languages():
    for key,pair in TEXT.items():
        assert len(pair)==2
        assert all(isinstance(value,str) and value for value in pair)
        assert translator("en")(key,time="00:01")
        assert translator("fr")(key,time="00:01")
