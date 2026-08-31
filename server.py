import hashlib
import json
import os
import re
import sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'taskhive.db')


def db_connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db_connect()
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            created_at TEXT NOT NULL,
            last_login TEXT
        )
        '''
    )
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS auth_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            name TEXT,
            email TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        '''
    )
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        '''
    )
    conn.execute(
        '''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name TEXT NOT NULL,
            user_email TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            budget TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Open',
            created_at TEXT NOT NULL
        )
        '''
    )

    try:
        conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'admin'")
    except sqlite3.OperationalError:
        pass

    try:
        conn.execute("ALTER TABLE tasks ADD COLUMN status TEXT NOT NULL DEFAULT 'Open'")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


class TaskHiveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/users':
            self._send_json(self._list_users())
            return

        if path == '/api/logs':
            self._send_json(self._list_logs())
            return

        if path == '/api/tasks':
            self._send_json(self._list_tasks())
            return

        if path == '/api/dashboard':
            self._send_json(self._dashboard_summary())
            return

        if path in ('/', '/index.html'):
            file_path = os.path.join(BASE_DIR, 'index.html')
        else:
            file_path = os.path.join(BASE_DIR, path.lstrip('/'))

        if os.path.isfile(file_path):
            self._serve_file(file_path)
            return

        self.send_response(404)
        self.end_headers()
        self.wfile.write(b'Not found')

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/signup':
            self._handle_signup()
            return

        if path == '/api/login':
            self._handle_login()
            return

        if path == '/api/tasks':
            self._handle_create_task()
            return

        if path == '/api/users':
            self._handle_create_user()
            return

        self.send_response(404)
        self.end_headers()
        self.wfile.write(b'Endpoint not found')

    def do_PUT(self):
        path = urlparse(self.path).path
        if re.match(r'/api/tasks/\d+$', path):
            self._handle_update_task(path)
            return
        if re.match(r'/api/users/\d+$', path):
            self._handle_update_user(path)
            return
        self.send_response(404)
        self.end_headers()
        self.wfile.write(b'Endpoint not found')

    def do_DELETE(self):
        path = urlparse(self.path).path
        if re.match(r'/api/tasks/\d+$', path):
            self._handle_delete_task(path)
            return
        if re.match(r'/api/users/\d+$', path):
            self._handle_delete_user(path)
            return
        self.send_response(404)
        self.end_headers()
        self.wfile.write(b'Endpoint not found')

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def _read_json(self):
        length = int(self.headers.get('Content-Length', '0'))
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            return json.loads(raw.decode('utf-8'))
        except json.JSONDecodeError:
            return {}

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, file_path):
        content_type = 'text/html'
        if file_path.endswith('.css'):
            content_type = 'text/css'
        elif file_path.endswith('.js'):
            content_type = 'application/javascript'
        elif file_path.endswith('.png'):
            content_type = 'image/png'
        elif file_path.endswith('.jpg') or file_path.endswith('.jpeg'):
            content_type = 'image/jpeg'

        with open(file_path, 'rb') as f:
            data = f.read()

        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _list_users(self):
        conn = db_connect()
        rows = conn.execute('SELECT id, name, email, role, created_at, last_login FROM users ORDER BY id DESC').fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def _list_logs(self):
        conn = db_connect()
        rows = conn.execute('SELECT id, type, name, email, created_at FROM auth_log ORDER BY id DESC').fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def _list_tasks(self):
        conn = db_connect()
        rows = conn.execute(
            'SELECT id, user_name, user_email, title, category, budget, description, status, created_at FROM tasks ORDER BY id DESC LIMIT 50'
        ).fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def _dashboard_summary(self):
        tasks = self._list_tasks()
        total_tasks = len(tasks)
        resolved_count = min(94, max(12, total_tasks * 5))
        open_count = max(8, total_tasks * 2)
        escalation_count = max(2, total_tasks)
        user_count = len(self._list_users())

        return {
            'metrics': {
                'open_tasks': open_count,
                'resolved_rate': f"{min(99, max(82, 80 + total_tasks * 2)):.0f}%",
                'avg_reply': '18m',
                'escalations': escalation_count,
                'total_users': user_count,
                'total_tasks': total_tasks,
                'resolved_count': resolved_count,
            },
            'tasks': tasks,
            'users': self._list_users(),
        }

    def _handle_signup(self):
        payload = self._read_json()
        name = str(payload.get('name', '')).strip()
        email = str(payload.get('email', '')).strip().lower()
        password = str(payload.get('password', '')).strip()

        if not name or not email or not password:
            self._send_json({'error': 'Name, email and password are required.'}, 400)
            return

        conn = db_connect()
        existing = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        if existing:
            conn.close()
            self._send_json({'error': 'An account with this email already exists.'}, 409)
            return

        created_at = datetime.utcnow().isoformat() + 'Z'
        conn.execute(
            'INSERT INTO users (name, email, password, created_at, last_login) VALUES (?, ?, ?, ?, ?)',
            (name, email, hash_password(password), created_at, None),
        )
        conn.execute(
            'INSERT INTO auth_log (type, name, email, created_at) VALUES (?, ?, ?, ?)',
            ('signup', name, email, created_at),
        )
        conn.execute(
            'INSERT INTO sessions (name, email, created_at) VALUES (?, ?, ?)',
            (name, email, created_at),
        )
        conn.commit()
        conn.close()

        self._send_json({
            'message': 'Account created successfully.',
            'user': {'name': name, 'email': email}
        }, 201)

    def _handle_login(self):
        payload = self._read_json()
        email = str(payload.get('email', '')).strip().lower()
        password = str(payload.get('password', '')).strip()

        if not email or not password:
            self._send_json({'error': 'Email and password are required.'}, 400)
            return

        conn = db_connect()
        user = conn.execute(
            'SELECT * FROM users WHERE email = ? AND password = ?',
            (email, hash_password(password)),
        ).fetchone()

        if not user:
            conn.close()
            self._send_json({'error': 'Invalid email or password.'}, 401)
            return

        logged_at = datetime.utcnow().isoformat() + 'Z'
        conn.execute(
            'UPDATE users SET last_login = ? WHERE id = ?',
            (logged_at, user['id']),
        )
        conn.execute(
            'INSERT INTO auth_log (type, name, email, created_at) VALUES (?, ?, ?, ?)',
            ('login', user['name'], user['email'], logged_at),
        )
        conn.execute(
            'INSERT INTO sessions (name, email, created_at) VALUES (?, ?, ?)',
            (user['name'], user['email'], logged_at),
        )
        conn.commit()
        conn.close()

        self._send_json({
            'message': 'Login successful.',
            'user': {'name': user['name'], 'email': user['email']}
        }, 200)

    def _handle_create_task(self):
        payload = self._read_json()
        user_name = str(payload.get('user_name', '')).strip()
        user_email = str(payload.get('user_email', '')).strip().lower()
        title = str(payload.get('title', '')).strip()
        category = str(payload.get('category', '')).strip()
        budget = str(payload.get('budget', '')).strip()
        description = str(payload.get('description', '')).strip()
        status = str(payload.get('status', 'Open')).strip() or 'Open'

        if not user_name or not user_email or not title or not category or not budget or not description:
            self._send_json({'error': 'All task fields are required.'}, 400)
            return

        created_at = datetime.utcnow().isoformat() + 'Z'
        conn = db_connect()
        conn.execute(
            'INSERT INTO tasks (user_name, user_email, title, category, budget, description, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (user_name, user_email, title, category, budget, description, status, created_at),
        )
        conn.commit()
        conn.close()

        self._send_json({
            'message': 'Task saved successfully.',
            'task': {
                'user_name': user_name,
                'user_email': user_email,
                'title': title,
                'category': category,
                'budget': budget,
                'description': description,
                'status': status,
                'created_at': created_at,
            }
        }, 201)

    def _handle_update_task(self, path):
        task_id = int(path.rsplit('/', 1)[-1])
        payload = self._read_json()
        title = str(payload.get('title', '')).strip()
        category = str(payload.get('category', '')).strip()
        budget = str(payload.get('budget', '')).strip()
        description = str(payload.get('description', '')).strip()
        status = str(payload.get('status', 'Open')).strip() or 'Open'

        conn = db_connect()
        if title or category or budget or description:
            conn.execute(
                'UPDATE tasks SET title = ?, category = ?, budget = ?, description = ?, status = ? WHERE id = ?',
                (title or conn.execute('SELECT title FROM tasks WHERE id = ?', (task_id,)).fetchone()['title'],
                 category or conn.execute('SELECT category FROM tasks WHERE id = ?', (task_id,)).fetchone()['category'],
                 budget or conn.execute('SELECT budget FROM tasks WHERE id = ?', (task_id,)).fetchone()['budget'],
                 description or conn.execute('SELECT description FROM tasks WHERE id = ?', (task_id,)).fetchone()['description'],
                 status,
                 task_id),
            )
        else:
            conn.execute('UPDATE tasks SET status = ? WHERE id = ?', (status, task_id))
        conn.commit()
        conn.close()
        self._send_json({'message': 'Task updated successfully.'}, 200)

    def _handle_delete_task(self, path):
        task_id = int(path.rsplit('/', 1)[-1])
        conn = db_connect()
        conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
        conn.commit()
        conn.close()
        self._send_json({'message': 'Task deleted successfully.'}, 200)

    def _handle_create_user(self):
        payload = self._read_json()
        name = str(payload.get('name', '')).strip()
        email = str(payload.get('email', '')).strip().lower()
        password = str(payload.get('password', '')).strip()
        role = str(payload.get('role', 'admin')).strip() or 'admin'

        if not name or not email or not password:
            self._send_json({'error': 'Name, email and password are required.'}, 400)
            return

        conn = db_connect()
        existing = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        if existing:
            conn.close()
            self._send_json({'error': 'User already exists.'}, 409)
            return

        created_at = datetime.utcnow().isoformat() + 'Z'
        cursor = conn.execute(
            'INSERT INTO users (name, email, password, role, created_at, last_login) VALUES (?, ?, ?, ?, ?, ?)',
            (name, email, hash_password(password), role, created_at, None),
        )
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()

        self._send_json({'message': 'User created successfully.', 'user': {'id': user_id, 'name': name, 'email': email, 'role': role}}, 201)

    def _handle_update_user(self, path):
        user_id = int(path.rsplit('/', 1)[-1])
        payload = self._read_json()
        role = str(payload.get('role', '')).strip() or None
        name = str(payload.get('name', '')).strip() or None
        email = str(payload.get('email', '')).strip().lower() or None

        if not role and not name and not email:
            self._send_json({'error': 'No user changes provided.'}, 400)
            return

        conn = db_connect()
        fields = []
        values = []
        if role:
            fields.append('role = ?')
            values.append(role)
        if name:
            fields.append('name = ?')
            values.append(name)
        if email:
            fields.append('email = ?')
            values.append(email)
        values.append(user_id)
        conn.execute(f'UPDATE users SET {", ".join(fields)} WHERE id = ?', tuple(values))
        conn.commit()
        conn.close()
        self._send_json({'message': 'User updated successfully.'}, 200)

    def _handle_delete_user(self, path):
        user_id = int(path.rsplit('/', 1)[-1])
        conn = db_connect()
        conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        conn.close()
        self._send_json({'message': 'User deleted successfully.'}, 200)


if __name__ == '__main__':
    init_db()
    server = ThreadingHTTPServer(('0.0.0.0', 8000), TaskHiveHandler)
    print('TaskHive server running at http://localhost:8000')
    server.serve_forever()
