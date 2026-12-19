"""V11 update: preserve credentials, databases, public cache and API modules."""
from pathlib import Path
from datetime import datetime
import shutil
import sys

FILES=('app.py','experience.py','browser_tools/index.html')

def update(src,dst):
    src,dst=Path(src),Path(dst)
    if src.resolve()==dst.resolve():raise ValueError('Choose the existing project folder.')
    if not all((dst/f).is_file() for f in ('app.py','intent.py','source_cache.py','google_places.py')):raise ValueError('Existing V10 project not found.')
    if not all((src/f).is_file() for f in FILES):raise ValueError('Incomplete update package.')
    backup=dst/'backup_before_v11'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    backup.mkdir(parents=True)
    gi=dst/'.gitignore';old=gi.read_text(encoding='utf-8') if gi.exists() else ''
    if gi.exists():shutil.copy2(gi,backup/'.gitignore')
    for f in FILES:
        if (dst/f).is_file():
            (backup/f).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dst/f,backup/f)
    # Exclude all versioned backup folders; never read or copy credentials.
    if 'backup_before_*/' not in old.splitlines():
        with gi.open('a',encoding='utf-8') as out:out.write('\nbackup_before_*/\n')
    for f in FILES:
        (dst/f).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/f,dst/f)
    return backup

if __name__=='__main__':
    try:
        target=Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'Downloads'/'CafeFinder_V7'/'CafeFinder'
        backup=update(Path(__file__).resolve().parent,target)
        print('V11 update successful!');print('Target:',target);print('Backup:',backup)
        print('API key, search engine, CSV, cache and databases preserved.')
    except (OSError,ValueError) as exc:print('Update failed:',exc);sys.exit(1)
