"""SQLite-backed, human-moderated community reports for a single-instance demo."""
from __future__ import annotations
import json
from contextlib import contextmanager
import sqlite3
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit

ALLOWED={'hours','limit','minutes','socket','wifi','pet','savory','min_spend','min_rule'}

@contextmanager
def connect(path: Path):
    db=sqlite3.connect(path,timeout=10)
    try:
        db.execute('''CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT, cafe_id TEXT NOT NULL,
        cafe_name TEXT NOT NULL, fields_json TEXT NOT NULL,
        evidence_url TEXT, note TEXT, status TEXT NOT NULL DEFAULT 'pending',
        submitted_at TEXT NOT NULL, reviewed_at TEXT)''')
        db.execute('''CREATE TABLE IF NOT EXISTS approved (
        cafe_id TEXT PRIMARY KEY, fields_json TEXT NOT NULL, reviewed_at TEXT NOT NULL)''')
        db.commit()
        yield db
        db.commit()
    finally:
        db.close()

def valid_evidence_url(url:str)->bool:
    if not url:return True
    try:
        parsed=urlsplit(url)
        return parsed.scheme in ('http','https') and bool(parsed.netloc) and len(url)<=400
    except ValueError:return False

def add_report(db_path:Path,cafe_id:str,name:str,fields:dict,evidence_url:str,note:str)->int:
    fields={k:v for k,v in fields.items() if k in ALLOWED and v not in (None,'','不回報')}
    if not fields:raise ValueError('請至少填寫一項店家資訊。')
    if not valid_evidence_url(evidence_url):raise ValueError('佐證網址必須是 http 或 https 網址。')
    if len(note)>500:raise ValueError('補充說明過長。')
    if len(str(cafe_id))>150 or len(str(name))>150:raise ValueError('店家資訊不正確。')
    now=datetime.now(timezone.utc).isoformat()
    with connect(db_path) as db:
        cur=db.execute('INSERT INTO reports (cafe_id,cafe_name,fields_json,evidence_url,note,submitted_at) VALUES (?,?,?,?,?,?)',
            (str(cafe_id),str(name),json.dumps(fields,ensure_ascii=False),evidence_url,note,now))
        return cur.lastrowid

def pending(db_path:Path):
    with connect(db_path) as db:
        return [dict(id=r[0],cafe_id=r[1],cafe_name=r[2],fields=json.loads(r[3]),
                     evidence_url=r[4],note=r[5],submitted_at=r[6])
                for r in db.execute('SELECT id,cafe_id,cafe_name,fields_json,evidence_url,note,submitted_at FROM reports WHERE status=? ORDER BY id DESC',('pending',)).fetchall()]

def review(db_path:Path,report_id:int,approve:bool):
    now=datetime.now(timezone.utc).isoformat()
    with connect(db_path) as db:
        db.execute('BEGIN IMMEDIATE')
        report=db.execute('SELECT cafe_id,fields_json FROM reports WHERE id=? AND status=?',(report_id,'pending')).fetchone()
        if not report:return False
        if approve:
            row=db.execute('SELECT fields_json FROM approved WHERE cafe_id=?',(report[0],)).fetchone()
            values=json.loads(row[0]) if row else {}
            values.update(json.loads(report[1]))
            db.execute('INSERT INTO approved(cafe_id,fields_json,reviewed_at) VALUES(?,?,?) ON CONFLICT(cafe_id) DO UPDATE SET fields_json=excluded.fields_json,reviewed_at=excluded.reviewed_at',
                (report[0],json.dumps(values,ensure_ascii=False),now))
        db.execute('UPDATE reports SET status=?,reviewed_at=? WHERE id=?',('approved' if approve else 'rejected',now,report_id))
        return True

def approved(db_path:Path):
    with connect(db_path) as db:
        return {r[0]:{'fields':json.loads(r[1]),'reviewed_at':r[2]} for r in
                db.execute('SELECT cafe_id,fields_json,reviewed_at FROM approved').fetchall()}
