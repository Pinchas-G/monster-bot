import aiosqlite
import uuid
from datetime import datetime, timedelta
import config

async def init_db():
    async with aiosqlite.connect(config.DB_NAME) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, role TEXT DEFAULT 'user', joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        await db.execute('''CREATE TABLE IF NOT EXISTS tokens (token TEXT PRIMARY KEY, created_by INTEGER, max_uses INTEGER, current_uses INTEGER DEFAULT 0, expiry_date TIMESTAMP, is_active BOOLEAN DEFAULT 1)''')
        await db.commit()

async def add_user(user_id, username, role='user'):
    async with aiosqlite.connect(config.DB_NAME) as db:
        await db.execute('INSERT OR IGNORE INTO users (user_id, username, role) VALUES (?, ?, ?)', (user_id, username, role))
        await db.commit()

async def get_user_role(user_id):
    if int(user_id) == int(config.ADMIN_ID): return 'admin'
    async with aiosqlite.connect(config.DB_NAME) as db:
        cursor = await db.execute('SELECT role FROM users WHERE user_id = ?', (user_id,))
        row = await cursor.fetchone()
        return row[0] if row else None

async def create_token(creator_id, hours=24, uses=5):
    token = str(uuid.uuid4())[:8]
    expiry = datetime.now() + timedelta(hours=hours)
    async with aiosqlite.connect(config.DB_NAME) as db:
        await db.execute('INSERT INTO tokens (token, created_by, max_uses, expiry_date) VALUES (?, ?, ?, ?)', (token, creator_id, uses, expiry))
        await db.commit()
    return token

async def validate_token(token):
    async with aiosqlite.connect(config.DB_NAME) as db:
        cursor = await db.execute('SELECT * FROM tokens WHERE token = ?', (token,))
        row = await cursor.fetchone()
        if not row: return False, "קוד לא קיים"
        if row[5] == 0: return False, "הקוד בוטל"
        if row[3] >= row[2]: return False, "הקוד נוצל במלואו"
        if datetime.strptime(row[4], '%Y-%m-%d %H:%M:%S.%f') < datetime.now(): return False, "פג תוקף הקוד"
        await db.execute('UPDATE tokens SET current_uses = current_uses + 1 WHERE token = ?', (token,))
        await db.commit()
        return True, "הצלחה"
