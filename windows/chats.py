from pathlib import Path
import sqlite3


class Chats:
    def __init__(self,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS chat(id INTEGER PRIMARY KEY,title TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS turn(id INTEGER PRIMARY KEY,chat_id INTEGER NOT NULL,
                speaker TEXT NOT NULL,body TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS chat_turn ON turn(chat_id,id);
        """)

        if "source" not in {row[1] for row in self.db.execute("PRAGMA table_info(turn)")}:
            with self.db:self.db.execute("ALTER TABLE turn ADD COLUMN source TEXT")

    def turns(self,chat):
        return self.db.execute("SELECT speaker,body,source FROM turn WHERE chat_id=? ORDER BY id",(chat,)).fetchall()

    def prune(self,current):
        with self.db:self.db.execute("DELETE FROM chat WHERE id<>? AND NOT EXISTS(SELECT 1 FROM turn WHERE chat_id=chat.id)",(current,))

    def rename(self,chat,title):
        with self.db:self.db.execute("UPDATE chat SET title=? WHERE id=?",(title,chat))

    def delete(self,ids):
        with self.db:
            for key in ids:
                self.db.execute("DELETE FROM turn WHERE chat_id=?",(key,))
                self.db.execute("DELETE FROM chat WHERE id=?",(key,))

    def create(self):
        with self.db:
            return self.db.execute("INSERT INTO chat(title) VALUES ('New chat')").lastrowid

    def list(self):
        return self.db.execute("SELECT id,title FROM chat ORDER BY id DESC").fetchall()

    def add(self,chat,speaker,text,source=None):
        with self.db:
            if speaker=="You" and not self.db.execute("SELECT 1 FROM turn WHERE chat_id=? LIMIT 1",(chat,)).fetchone():
                self.db.execute("UPDATE chat SET title=? WHERE id=?",(" ".join(text.split())[:60],chat))
            self.db.execute("INSERT INTO turn(chat_id,speaker,body,source) VALUES (?,?,?,?)",(chat,speaker,text,source))

    def transcript(self,chat):
        rows=self.db.execute("SELECT speaker,body FROM turn WHERE chat_id=? ORDER BY id",(chat,))
        return "\n\n".join(f"{speaker}: {body}" for speaker,body in rows)


def context_for(history,vision):
    # Fold every chunk into a running digest when the conversation exceeds the local context.
    if len(history.encode("utf-8"))<=4600:return history
    digest=""
    while history:
        chunk=history.encode("utf-8")[:3500].decode("utf-8","ignore")
        history=history[len(chunk):]
        digest=vision.ask(None,"Update the conversation notes using this next passage. Keep names, user preferences, decisions and unresolved questions. Previous notes:\n"+digest+"\nNext passage:\n"+chunk)
    return digest
