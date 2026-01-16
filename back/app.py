from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room
from flask_cors import CORS
import sqlite3, time
from werkzeug.security import generate_password_hash, check_password_hash

# =============================
# APP SETUP
# =============================
app = Flask(__name__, template_folder="../front")
app.config["SECRET_KEY"] = "chat_secret_key"
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# =============================
# STORAGE (IN-MEMORY)
# =============================
authenticated = {}       # sid -> username
online_users = {}        # username -> sid
user_domain = {}         # sid -> domain
private_messages = {}    # room_id -> list of messages

# =============================
# DATABASE
# =============================
def get_db():
    return sqlite3.connect("users.db")

# =============================
# PRIVATE ROOM FUNCTION
# =============================
def get_private_room(user1, user2):
    users = sorted([user1, user2])
    return f"private_{users[0]}_{users[1]}"

# =============================
# ROUTE
# =============================
@app.route("/")
def index():
    return render_template("index.html")

# =============================
# DISCONNECT
# =============================
@socketio.on("disconnect")
def disconnect():
    sid = request.sid
    username = authenticated.pop(sid, None)

    if username:
        online_users.pop(username, None)
        domain = user_domain.pop(sid, None)

        if domain:
            users_in_domain = [
                uname for uname, s in online_users.items()
                if user_domain.get(s) == domain
            ]
            for uname, s in online_users.items():
                if user_domain.get(s) == domain:
                    emit("domain_users", users_in_domain, to=s)

# =============================
# REGISTER
# =============================
@socketio.on("register")
def register(data):
    username = data.get("username")
    password = data.get("password")

    hashed = generate_password_hash(password)

    try:
        db = get_db()
        cur = db.cursor()
        cur.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, hashed)
        )
        db.commit()
        db.close()
        emit("auth_success", "Registration successful")
    except sqlite3.IntegrityError:
        emit("auth_error", "Username already exists")

# =============================
# LOGIN
# =============================
@socketio.on("login")
def login(data):
    username = data.get("username")
    password = data.get("password")

    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT password FROM users WHERE username=?", (username,))
    row = cur.fetchone()
    db.close()

    if not row or not check_password_hash(row[0], password):
        emit("auth_error", "Invalid credentials")
        return

    authenticated[request.sid] = username
    online_users[username] = request.sid

    emit("login_success", {"username": username})

# =============================
# JOIN DOMAIN
# =============================
@socketio.on("join_chat")
def join_chat(data):
    sid = request.sid
    domain = data.get("domain")

    user_domain[sid] = domain

    users_in_domain = [
        uname for uname, s in online_users.items()
        if user_domain.get(s) == domain
    ]

    for uname, s in online_users.items():
        if user_domain.get(s) == domain:
            emit("domain_users", users_in_domain, to=s)

# =============================
# START PRIVATE CHAT (FINAL FIX)
# =============================
@socketio.on("start_private_chat")
def start_private_chat(data):
    sid = request.sid
    target_username = data.get("username")

    if sid not in authenticated or target_username not in online_users:
        return

    username = authenticated[sid]
    target_sid = online_users[target_username]

    room_id = get_private_room(username, target_username)

    join_room(room_id, sid=sid)
    join_room(room_id, sid=target_sid)

    # 🔑 STEP 1: notify both users FIRST
    emit("private_chat_started",
         {"room": room_id, "user": target_username},
         to=sid)

    emit("private_chat_started",
         {"room": room_id, "user": username},
         to=target_sid)

    # 🔑 STEP 2: send history AFTER (prevents frontend wipe)
    messages = private_messages.get(room_id, [])
    for msg in messages:
        emit("receive_message", msg, to=sid)
        emit("receive_message", msg, to=target_sid)

# =============================
# PRIVATE MESSAGE
# =============================
@socketio.on("chat_message")
def chat_message(data):
    room_id = data.get("room")

    message_data = {
        "user": authenticated.get(request.sid),
        "text": data.get("message"),
        "time": time.strftime("%H:%M")
    }

    private_messages.setdefault(room_id, []).append(message_data)

    emit("receive_message", message_data, room=room_id)

# =============================
# RUN SERVER
# =============================
if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
