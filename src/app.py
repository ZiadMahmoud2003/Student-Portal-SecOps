#!/usr/bin/env python3
"""
Student Portal Labs v8
Local classroom lab only.

Main scenario:
1. Student logs in using a provided username/password.
2. Profile link opens the logged-in student's own profile.
3. In Burp Suite, changing the id parameter reveals another student's profile.
4. Login query is intentionally vulnerable to SQL Injection.

Run:
  python3 app.py

Open:
  http://localhost:3000
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote_plus, quote_plus
import sqlite3
import json
import os
import html
import time
import secrets

# BLUE TEAM FIX: Bind to localhost so attackers must go through the Apache WAF
HOST = "127.0.0.1"
PORT = 3000
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "portal.db")

SESSIONS = {}
FAILED_LOGINS = {}


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT,
        password TEXT,
        name TEXT,
        email TEXT,
        role TEXT,
        department TEXT,
        gpa TEXT,
        advisor_note TEXT,
        api_key TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT,
        title TEXT,
        instructor TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        message TEXT,
        created_at TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS grades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        course TEXT,
        grade TEXT
    )
    """)

    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany(
            "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (101, "mona", "mona123", "Mona Ahmed", "mona@student.local", "student", "Cybersecurity", "3.8", "Scholarship candidate", "Mona-API-KEY-7F3A-2026"),
                (102, "omar", "omar123", "Omar Ali", "omar@student.local", "student", "Computer Science", "3.2", "Needs academic follow-up", "Omar-API-KEY-91B2-2026"),
                (103, "sara", "sara123", "Sara Mahmoud", "sara@student.local", "student", "Information Systems", "3.6", "Advisor meeting scheduled", "Sara-API-KEY-55CD-2026"),
                (1, "admin", "admin123", "Admin User", "admin@portal.local", "admin", "IT Department", "-", "System administrator account", "Admin-API-KEY-ROOT-2026"),
            ],
        )

    c.execute("SELECT COUNT(*) FROM courses")
    if c.fetchone()[0] == 0:
        c.executemany(
            "INSERT INTO courses (code, title, instructor) VALUES (?, ?, ?)",
            [
                ("CNS401", "Computer and Network Security", "Dr. Salma"),
                ("WEB302", "Web Security", "Dr. Hany"),
                ("NET201", "Network Fundamentals", "Dr. Karim"),
            ],
        )

    c.execute("SELECT COUNT(*) FROM grades")
    if c.fetchone()[0] == 0:
        c.executemany(
            "INSERT INTO grades (student_id, course, grade) VALUES (?, ?, ?)",
            [
                (101, "Computer and Network Security", "A"),
                (101, "Web Security", "A-"),
                (102, "Computer and Network Security", "B+"),
                (102, "Web Security", "B"),
                (103, "Computer and Network Security", "A-"),
                (103, "Network Fundamentals", "B+"),
            ],
        )

    c.execute("SELECT COUNT(*) FROM feedback")
    if c.fetchone()[0] == 0:
        c.execute(
            "INSERT INTO feedback (name, message, created_at) VALUES (?, ?, ?)",
            ("Course Admin", "Welcome to the course feedback board.", time.strftime("%Y-%m-%d %H:%M:%S")),
        )

    conn.commit()
    conn.close()


def query_db(sql, params=()):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(sql, params)
    rows = c.fetchall()
    conn.close()
    return rows


def execute_db(sql, params=()):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(sql, params)
    conn.commit()
    conn.close()


def parse_cookies(cookie_header):
    cookies = {}
    if not cookie_header:
        return cookies
    for part in cookie_header.split(";"):
        if "=" in part:
            key, value = part.strip().split("=", 1)
            cookies[key] = value
    return cookies


def get_user_from_session(cookie_header):
    cookies = parse_cookies(cookie_header)
    sid = cookies.get("session")
    if sid and sid in SESSIONS:
        return SESSIONS[sid]
    return None


def render_page(title, body, user=None, active="dashboard"):
    if user:
        profile_href = "/profile"
        login_item = '<a href="/logout">Logout</a>'
        user_box = f"""
        <div class="user-box">
          <div class="avatar-mini">{html.escape(user['name'][0])}</div>
          <div>
            <b>{html.escape(user['name'])}</b>
            <span>{html.escape(user['role'])}</span>
          </div>
        </div>
        """
    else:
        profile_href = "/login"
        login_item = '<a class="active-login" href="/login">Login</a>'
        user_box = """
        <div class="user-box">
          <div class="avatar-mini">?</div>
          <div>
            <b>Guest</b>
            <span>Not signed in</span>
          </div>
        </div>
        """

    nav = [
        ("dashboard", "/", "Dashboard"),
        ("courses", "/courses", "Courses"),
        ("grades", "/grades", "My Grades"),
        ("feedback", "/feedback", "Feedback"),
        ("files", "/files", "Files"),
        ("profile", profile_href, "My Profile"),
        ("account", "/account", "Account"),
    ]

    nav_html = ""
    for key, href, label in nav:
        cls = "active" if key == active else ""
        nav_html += f'<a class="{cls}" href="{href}">{label}</a>'
    nav_html += login_item

    return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>{title} | Student Portal</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="stylesheet" href="/static/style.css">
</head>
<body>
  <aside class="sidebar">
    <div class="logo">
      <div class="logo-mark">SP</div>
      <div>
        <div class="logo-title">Student Portal</div>
        <div class="logo-subtitle">Faculty Services</div>
      </div>
    </div>

    {user_box}

    <nav>{nav_html}</nav>

    <div class="side-note">
      <b>Portal Notice</b>
      <span>Use the portal to view courses, grades, files, and student profile details.</span>
    </div>
  </aside>

  <main class="main">
    <header class="header">
      <div>
        <h1>{title}</h1>
        <p>Academic services dashboard</p>
      </div>
      <a class="small-link" href="/api/me">API</a>
    </header>
    {body}
  </main>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    def current_user(self):
        return get_user_from_session(self.headers.get("Cookie"))

    def require_login(self):
        user = self.current_user()
        if not user:
            self.redirect("/login?msg=Please sign in first")
            return None
        return user

    def send_html(self, body, status=200, headers=None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj, status=200):
        data = json.dumps(obj, indent=2).encode("utf-8")
        origin = self.headers.get("Origin", "*")

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))

        # Intentionally permissive CORS behavior for lab use.
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Credentials", "true")
        self.send_header("Vary", "Origin")

        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location, headers=None):
        self.send_response(302)
        self.send_header("Location", location)
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()

    def parse_post(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        data = parse_qs(raw)
        return {k: v[0] for k, v in data.items()}

    def do_OPTIONS(self):
        origin = self.headers.get("Origin", "*")
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Credentials", "true")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Requested-With")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path.startswith("/static/"):
            self.static(path)
        elif path == "/":
            self.dashboard(qs)
        elif path == "/courses":
            self.courses(qs)
        elif path == "/grades":
            self.grades()
        elif path == "/feedback":
            self.feedback()
        elif path == "/files":
            self.files()
        elif path == "/download":
            self.download(qs)
        elif path == "/profile":
            self.profile(qs)
        elif path == "/account":
            self.account()
        elif path == "/accountDetails":
            self.account_details()
        elif path == "/login":
            self.login(qs)
        elif path == "/logout":
            self.logout()
        elif path == "/api/me":
            self.api_me()
        elif path == "/api/profile":
            self.api_profile(qs)
        else:
            user = self.current_user()
            self.send_html(render_page("Not Found", '<section class="card"><p>Page not found.</p></section>', user), 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/login":
            self.login_post()
        elif parsed.path == "/feedback":
            self.feedback_post()
        else:
            user = self.current_user()
            self.send_html(render_page("Not Found", '<section class="card"><p>Page not found.</p></section>', user), 404)

    def static(self, path):
        full_path = os.path.join(BASE_DIR, path.lstrip("/"))
        if not os.path.isfile(full_path):
            self.send_error(404)
            return
        with open(full_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        if path.endswith(".css"):
            self.send_header("Content-Type", "text/css")
        else:
            self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def dashboard(self, qs):
        user = self.current_user()
        search = qs.get("search", [""])[0]

        # Reflected XSS is intentionally hidden in this normal dashboard search result.
        search_result = ""
        if search:
            search_result = f"""
            <section class="card subtle">
              <p class="muted">Showing results for: <b>{search}</b></p>
            </section>
            """

        welcome_name = html.escape(user["name"]) if user else "Student"

        body = f"""
        <section class="hero">
          <div>
            <span class="eyebrow">Welcome</span>
            <h2>Hello, {welcome_name}. Manage your academic services from one place.</h2>
            <form class="searchbar" method="GET" action="/">
              <input name="search" placeholder="Search dashboard..." value="{html.escape(search)}">
              <button type="submit">Search</button>
            </form>
          </div>
          <div class="stats">
            <div><b>3</b><span>Courses</span></div>
            <div><b>6</b><span>Grades</span></div>
            <div><b>4</b><span>Services</span></div>
          </div>
        </section>

        {search_result}

        <section class="grid two">
          <div class="card">
            <h2>Latest Announcements</h2>
            <article class="announcement">
              <span>{time.strftime("%Y-%m-%d")}</span>
              <h3>Final Project Update</h3>
              <p>Please check your course portal regularly for updates.</p>
            </article>
            <article class="announcement">
              <span>{time.strftime("%Y-%m-%d")}</span>
              <h3>Lab Reminder</h3>
              <p>Bring your laptop and configure your browser proxy before lab time.</p>
            </article>
          </div>
          <div class="card">
            <h2>Quick Actions</h2>
            <div class="service-list">
              <a href="/courses">View Courses</a>
              <a href="/grades">View My Grades</a>
              <a href="/feedback">Submit Feedback</a>
              <a href="/files">Download Files</a>
            </div>
          </div>
        </section>
        """
        self.send_html(render_page("Dashboard", body, user, active="dashboard"))

    def courses(self, qs):
        user = self.current_user()
        rows = query_db("SELECT code, title, instructor FROM courses")
        table = ""
        for r in rows:
            table += f"<tr><td>{html.escape(r[0])}</td><td>{html.escape(r[1])}</td><td>{html.escape(r[2])}</td></tr>"

        body = f"""
        <section class="card">
          <h2>Current Courses</h2>
          <table>
            <thead><tr><th>Code</th><th>Course</th><th>Instructor</th></tr></thead>
            <tbody>{table}</tbody>
          </table>
        </section>
        """
        self.send_html(render_page("Courses", body, user, active="courses"))

    def grades(self):
        user = self.require_login()
        if not user:
            return

        rows = query_db("SELECT course, grade FROM grades WHERE student_id = ?", (user["id"],))
        table = ""
        for r in rows:
            table += f"<tr><td>{html.escape(r[0])}</td><td>{html.escape(r[1])}</td></tr>"

        body = f"""
        <section class="card">
          <h2>Grades for {html.escape(user['name'])}</h2>
          <table>
            <thead><tr><th>Course</th><th>Grade</th></tr></thead>
            <tbody>{table}</tbody>
          </table>
        </section>
        """
        self.send_html(render_page("My Grades", body, user, active="grades"))

    def feedback(self):
        user = self.current_user()
        rows = query_db("SELECT name, message, created_at FROM feedback ORDER BY id DESC")
        items = ""
        for name, message, created in rows:
            # Stored XSS is intentionally possible here.
            items += f"""
            <article class="comment">
              <div><b>{name}</b><span>{created}</span></div>
              <p>{message}</p>
            </article>
            """

        default_name = html.escape(user["name"]) if user else ""
        body = f"""
        <section class="grid two">
          <div class="card">
            <h2>Submit Course Feedback</h2>
            <form method="POST" action="/feedback">
              <label>Name</label>
              <input name="name" value="{default_name}" placeholder="Your name">
              <label>Feedback</label>
              <textarea name="message" placeholder="Write your feedback"></textarea>
              <button type="submit">Submit</button>
            </form>
          </div>
          <div class="card">
            <h2>Recent Feedback</h2>
            {items}
          </div>
        </section>
        """
        self.send_html(render_page("Feedback", body, user, active="feedback"))

    def feedback_post(self):
        data = self.parse_post()
        name = data.get("name", "Anonymous")
        message = data.get("message", "")
        execute_db(
            "INSERT INTO feedback (name, message, created_at) VALUES (?, ?, ?)",
            (name, message, time.strftime("%Y-%m-%d %H:%M:%S")),
        )
        self.redirect("/feedback")

    def files(self):
        user = self.require_login()
        if not user:
            return

        body = """
        <section class="card">
          <h2>Download Center</h2>
          <p class="muted">Course documents and student resources.</p>
          <div class="file-list">
            <a href="/download?file=course-outline.txt">course-outline.txt</a>
            <a href="/download?file=lab-schedule.txt">lab-schedule.txt</a>
            <a href="/download?file=reading-list.txt">reading-list.txt</a>
          </div>
        </section>
        """
        self.send_html(render_page("Files", body, user, active="files"))

    def download(self, qs):
        user = self.require_login()
        if not user:
            return

        filename = unquote_plus(qs.get("file", [""])[0])
        unsafe_path = os.path.join(BASE_DIR, "files", filename)

        try:
            with open(unsafe_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            self.send_html(
                render_page(
                    "File Not Found",
                    f'<section class="card"><p>File not found: <code>{html.escape(filename)}</code></p></section>',
                    user,
                    active="files",
                ),
                404,
            )

    def profile(self, qs):
        user = self.require_login()
        if not user:
            return

        body = f"""
        <section class="card">
          <div class="profile" id="profile-card">
            <div class="avatar">?</div>
            <div>
              <h2>Loading profile...</h2>
              <p class="muted">Please wait while your academic profile is loaded.</p>
            </div>
          </div>
        </section>

        <script>
          async function loadProfile() {{
            const response = await fetch('/api/profile?id={user["id"]}', {{
              credentials: 'include'
            }});
            const data = await response.json();

            const firstLetter = data.name ? data.name.charAt(0) : '?';

            document.getElementById('profile-card').innerHTML = `
              <div class="avatar">${{firstLetter}}</div>
              <div>
                <h2>${{data.name}}</h2>
                <p><b>Student ID:</b> ${{data.id}}</p>
                <p><b>Email:</b> ${{data.email}}</p>
                <p><b>Role:</b> ${{data.role}}</p>
                <p><b>Department:</b> ${{data.department}}</p>
                <p><b>GPA:</b> ${{data.gpa}}</p>
                <p class="private"><b>Advisor Note:</b> ${{data.advisor_note}}</p>
              </div>
            `;
          }}

          loadProfile();
        </script>
        """
        self.send_html(render_page("My Profile", body, user, active="profile"))

    def account(self):
        user = self.require_login()
        if not user:
            return

        body = """
        <section class="card">
          <h2>Account Settings</h2>
          <p class="muted">Your account details are loaded securely from the portal API.</p>

          <div id="account-details" class="profile">
            <div class="avatar">?</div>
            <div>
              <h2>Loading account details...</h2>
              <p class="muted">Please wait.</p>
            </div>
          </div>
        </section>

        <script>
          async function loadAccountDetails() {
            const response = await fetch('/accountDetails', {
              credentials: 'include'
            });
            const data = await response.json();

            const firstLetter = data.name ? data.name.charAt(0) : '?';

            document.getElementById('account-details').innerHTML = `
              <div class="avatar">${firstLetter}</div>
              <div>
                <h2>${data.name}</h2>
                <p><b>Email:</b> ${data.email}</p>
                <p><b>Role:</b> ${data.role}</p>
                <p><b>Department:</b> ${data.department}</p>
                <p class="private"><b>API Key:</b> ${data.apiKey}</p>
              </div>
            `;
          }

          loadAccountDetails();
        </script>
        """
        self.send_html(render_page("Account", body, user, active="account"))

    def account_details(self):
        user = self.require_login()
        if not user:
            return

        rows = query_db(
            "SELECT id, name, email, role, department, api_key FROM users WHERE id = ?",
            (user["id"],),
        )

        if not rows:
            self.send_json({"error": "not found"}, 404)
            return

        r = rows[0]
        self.send_json({
            "id": r[0],
            "name": r[1],
            "email": r[2],
            "role": r[3],
            "department": r[4],
            "apiKey": r[5],
        })

    def login(self, qs):
        user = self.current_user()
        msg = qs.get("msg", [""])[0]
        notice = f'<div class="notice">{html.escape(msg)}</div>' if msg else ""

        body = f"""
        <section class="auth-card">
          <h2>Sign in to Student Portal</h2>
          {notice}
          <form method="POST" action="/login">
            <label>Username</label>
            <input name="username" placeholder="Username">
            <label>Password</label>
            <input type="password" name="password" placeholder="Password">
            <button type="submit">Sign in</button>
          </form>
          <p class="muted">Contact the faculty office if you cannot access your account.</p>
        </section>
        """
        self.send_html(render_page("Login", body, user, active="login"))

    def login_post(self):
        data = self.parse_post()
        username = data.get("username", "")
        password = data.get("password", "")
        ip = self.client_address[0]
        FAILED_LOGINS[ip] = FAILED_LOGINS.get(ip, 0) + 1

        sql = f"SELECT id, username, name, role FROM users WHERE username = '{username}' AND password = '{password}'"

        try:
            rows = query_db(sql)
        except Exception:
            rows = []

        if rows:
            user = {
                "id": rows[0][0],
                "username": rows[0][1],
                "name": rows[0][2],
                "role": rows[0][3],
            }
            sid = secrets.token_hex(16)
            SESSIONS[sid] = user

            cookie = f"session={sid}; Path=/; SameSite=Lax"
            self.redirect("/profile", headers={"Set-Cookie": cookie})
        else:
            body = f"""
            <section class="auth-card">
              <h2>Sign in to Student Portal</h2>
              <div class="notice error">Invalid username or password.</div>
              <p class="muted">Failed attempts from your IP: {FAILED_LOGINS[ip]}</p>
              <a class="button" href="/login">Try again</a>
            </section>
            """
            self.send_html(render_page("Login", body, None, active="login"), 401)

    def logout(self):
        self.redirect("/login?msg=Logged out", headers={"Set-Cookie": "session=; Path=/; Max-Age=0"})

    def api_me(self):
        user = self.current_user()
        if not user:
            self.send_json({"authenticated": False}, 401)
            return
        self.send_json({"authenticated": True, "user": user})

    def api_profile(self, qs):
        user = self.require_login()
        if not user:
            return

        requested_id = qs.get("id", [str(user["id"])])[0]

        # ---------------------------------------------------------
        # THE BLUE TEAM FIX: Broken Access Control / IDOR Patch
        # ---------------------------------------------------------
        if str(user["id"]) != str(requested_id) and user["role"] != "admin":
            self.send_json({"error": "Unauthorized Access. IDOR Blocked at Application Layer."}, 403)
            return
        # ---------------------------------------------------------

        try:
            rows = query_db(
                "SELECT id, name, email, role, department, gpa, advisor_note FROM users WHERE id = ?",
                (requested_id,)
            )
        except Exception:
            rows = []

        if not rows:
            self.send_json({"error": "not found"}, 404)
            return

        r = rows[0]
        self.send_json({
            "id": r[0],
            "name": r[1],
            "email": r[2],
            "role": r[3],
            "department": r[4],
            "gpa": r[5],
            "advisor_note": r[6],
        })

if __name__ == "__main__":
    init_db()
    print(f"Student Portal Labs v8 running on http://127.0.0.1:{PORT}")
    print("Local classroom use only. Do not expose online.")
    HTTPServer((HOST, PORT), Handler).serve_forever()
