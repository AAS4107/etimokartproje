import os
import sqlite3
import sys
import threading
import time

_istek = threading.Event()
_isci = None
_son = None


def al(db_yolu, klasor):
    os.makedirs(klasor, mode=0o700, exist_ok=True)
    hedef = os.path.join(klasor, "son.db")
    gecici = hedef + ".yeni"
    kaynak, kopya = sqlite3.connect(db_yolu), sqlite3.connect(gecici)
    try:
        kaynak.backup(kopya)
    finally:
        kopya.close()
        kaynak.close()
    os.chmod(gecici, 0o600)
    os.replace(gecici, hedef)


def _calis():
    while True:
        _istek.wait()
        _istek.clear()
        db_yolu, klasor = _son
        try:
            al(db_yolu, klasor)
        except (OSError, sqlite3.Error) as e:
            print("Yedek alınamadı:", e, file=sys.stderr, flush=True)
        time.sleep(5)


def iste(db_yolu, klasor):
    global _isci, _son
    _son = (db_yolu, klasor)
    _istek.set()
    if _isci is None:
        _isci = threading.Thread(target=_calis, daemon=True)
        _isci.start()


def oyuncu_sayisi(dosya):
    db = sqlite3.connect("file:%s?mode=ro" % dosya, uri=True)
    try:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("dosya bozuk")
        return db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        db.close()


if __name__ == "__main__":
    try:
        print(oyuncu_sayisi(sys.argv[1]))
    except sqlite3.Error:
        sys.exit(1)
