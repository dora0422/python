"""Persistent public-data cache; one worker per source, no Google data on disk."""
from __future__ import annotations
import json, threading, time, os
from pathlib import Path

class PublicCache:
    def __init__(self, path, loader, ttl=86400, retry_after=900):
        self.path=Path(path); self.loader=loader; self.ttl=ttl; self.retry_after=retry_after
        self.lock=threading.Lock(); self.rows=[]; self.updated=0.; self.last_attempt=0.; self.error=''; self.busy=False
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if isinstance(data['rows'],list): self.rows=data['rows']; self.updated=float(data['updated'])
        except (OSError,ValueError,KeyError,TypeError): pass

    def snapshot(self, force=False):
        with self.lock:
            now=time.time()
            if not self.busy and (force or now-self.updated>self.ttl) and now-self.last_attempt>=self.retry_after:
                self.busy=True; self.last_attempt=now
                threading.Thread(target=self._refresh,daemon=True).start()
            return list(self.rows), self.updated, self.busy, self.error

    def _refresh(self):
        try:
            rows=self.loader()
            if not rows: raise ValueError('empty source response')
            updated=time.time()
            self.path.parent.mkdir(parents=True,exist_ok=True)
            temp=self.path.with_suffix('.tmp')
            temp.write_text(json.dumps({'rows':rows,'updated':updated},ensure_ascii=False),encoding='utf-8')
            os.replace(temp,self.path)
            with self.lock:
                self.rows=rows; self.updated=updated; self.error=''
        except Exception as exc:
            with self.lock:self.error=type(exc).__name__
        finally:
            with self.lock:self.busy=False
