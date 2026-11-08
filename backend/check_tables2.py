import sqlite3
con = sqlite3.connect('taller.db')
rows = con.execute("SELECT name FROM sqlite_master WHERE type='table'")
for r in rows:
    print(r[0])
con.close()
