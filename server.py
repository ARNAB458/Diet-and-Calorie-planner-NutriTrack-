
#!/usr/bin/env python3
"""Diet & Calorie Planner - local demo server (Python standard library only)."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import sqlite3, json, hashlib, secrets, time, mimetypes

ROOT = Path(__file__).resolve().parent
DB = ROOT / "diet_planner.db"
TOKENS = {}  # demo sessions; cleared when server stops

FOODS = [
 ("Oats, dry",389,16.9,66.3,6.9,"100 g"),
 ("Banana",89,1.1,22.8,0.3,"100 g"),
 ("Boiled egg",155,12.6,1.1,10.6,"100 g"),
 ("Chicken breast, cooked",165,31.0,0.0,3.6,"100 g"),
 ("White rice, cooked",130,2.7,28.2,0.3,"100 g"),
 ("Whole wheat roti",297,9.0,52.0,4.0,"100 g"),
 ("Paneer",265,18.3,1.2,20.8,"100 g"),
 ("Milk, toned",60,3.1,4.8,3.0,"100 ml"),
 ("Curd, plain",98,11.0,3.4,4.3,"100 g"),
 ("Almonds",579,21.2,21.6,49.9,"100 g"),
 ("Apple",52,0.3,13.8,0.2,"100 g"),
 ("Dal, cooked",116,9.0,20.0,0.4,"100 g"),
 ("Mixed vegetables",65,2.5,12.0,0.5,"100 g"),
 ("Salmon, cooked",206,22.0,0.0,12.0,"100 g"),
 ("Peanut butter",588,25.0,20.0,50.0,"100 g"),
 ("Sweet potato, boiled",86,1.6,20.1,0.1,"100 g"),
 ("Tofu",144,17.3,2.8,8.7,"100 g"),
 ("Orange",47,0.9,11.8,0.1,"100 g"),
]

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
          salt TEXT NOT NULL, password_hash TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS profiles(
          user_id INTEGER PRIMARY KEY, age INTEGER, sex TEXT, height_cm REAL, weight_kg REAL,
          activity TEXT DEFAULT 'moderate', goal TEXT DEFAULT 'maintain',
          FOREIGN KEY(user_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS foods(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, kcal REAL, protein REAL,
          carbs REAL, fat REAL, basis TEXT);
        CREATE TABLE IF NOT EXISTS food_logs(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, food_id INTEGER,
          meal TEXT, grams REAL, log_date TEXT, kcal REAL, protein REAL, carbs REAL, fat REAL,
          FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(food_id) REFERENCES foods(id));
        """)
        if c.execute("SELECT COUNT(*) FROM foods").fetchone()[0] == 0:
            c.executemany("INSERT INTO foods(name,kcal,protein,carbs,fat,basis) VALUES(?,?,?,?,?,?)", FOODS)

def send_json(handler, obj, status=200):
    data = json.dumps(obj).encode()
    handler.send_response(status)
    handler.send_header("Content-Type","application/json; charset=utf-8")
    handler.send_header("Content-Length",str(len(data)))
    handler.send_header("Access-Control-Allow-Origin","*")
    handler.send_header("Access-Control-Allow-Headers","Content-Type, Authorization")
    handler.send_header("Access-Control-Allow-Methods","GET, POST, DELETE, OPTIONS")
    handler.end_headers()
    handler.wfile.write(data)

def body(handler):
    n = int(handler.headers.get("Content-Length",0))
    return json.loads(handler.rfile.read(n) or b"{}")

def auth(handler):
    token = handler.headers.get("Authorization","").replace("Bearer ","")
    return TOKENS.get(token)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args, directory=str(ROOT/"static"), **kwargs)
    def log_message(self, fmt, *args):
        print("[server]", fmt % args)
    def do_OPTIONS(self):
        send_json(self,{})
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/foods":
            q = parse_qs(urlparse(self.path).query).get("q",[""])[0].lower()
            with connect() as c:
                rows = c.execute("SELECT * FROM foods WHERE lower(name) LIKE ? ORDER BY name LIMIT 50", (f"%{q}%",)).fetchall()
            return send_json(self,[dict(r) for r in rows])
        uid = auth(self)
        if path.startswith("/api/") and not uid:
            return send_json(self,{"error":"Please log in first."},401)
        if path == "/api/me":
            with connect() as c:
                u=c.execute("SELECT id,name,email FROM users WHERE id=?",(uid,)).fetchone()
                p=c.execute("SELECT * FROM profiles WHERE user_id=?",(uid,)).fetchone()
            return send_json(self,{"user":dict(u),"profile":dict(p) if p else None})
        if path == "/api/logs":
            date=parse_qs(urlparse(self.path).query).get("date",[time.strftime("%Y-%m-%d")])[0]
            with connect() as c:
                rows=c.execute("""SELECT l.*,f.name AS food_name FROM food_logs l JOIN foods f ON f.id=l.food_id
                  WHERE l.user_id=? AND l.log_date=? ORDER BY l.id DESC""",(uid,date)).fetchall()
            return send_json(self,[dict(r) for r in rows])
        if path == "/api/stats":
            date=time.strftime("%Y-%m-%d")
            with connect() as c:
                p=c.execute("SELECT * FROM profiles WHERE user_id=?",(uid,)).fetchone()
                totals=c.execute("SELECT COALESCE(SUM(kcal),0) kcal,COALESCE(SUM(protein),0) protein,COALESCE(SUM(carbs),0) carbs,COALESCE(SUM(fat),0) fat FROM food_logs WHERE user_id=? AND log_date=?",(uid,date)).fetchone()
                week=c.execute("SELECT log_date, SUM(kcal) kcal FROM food_logs WHERE user_id=? AND log_date>=date('now','-6 days') GROUP BY log_date ORDER BY log_date",(uid,)).fetchall()
            return send_json(self,{"profile":dict(p) if p else None,"totals":dict(totals),"week":[dict(x) for x in week]})
        return super().do_GET()
    def do_POST(self):
        path=urlparse(self.path).path
        data=body(self)
        if path == "/api/register":
            name=data.get("name","").strip(); email=data.get("email","").strip().lower(); password=data.get("password","")
            if not name or "@" not in email or len(password)<8:
                return send_json(self,{"error":"Enter a name, valid email and password of at least 8 characters."},400)
            salt=secrets.token_hex(16)
            digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt.encode(),180000).hex()
            try:
                with connect() as c:
                    cur=c.execute("INSERT INTO users(name,email,salt,password_hash) VALUES(?,?,?,?)",(name,email,salt,digest))
                    uid=cur.lastrowid
                    c.execute("INSERT INTO profiles(user_id) VALUES(?)",(uid,))
            except sqlite3.IntegrityError:
                return send_json(self,{"error":"An account with this email already exists."},409)
            token=secrets.token_urlsafe(32); TOKENS[token]=uid
            return send_json(self,{"token":token,"name":name})
        if path == "/api/login":
            email=data.get("email","").strip().lower(); password=data.get("password","")
            with connect() as c: u=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
            if not u: return send_json(self,{"error":"Incorrect email or password."},401)
            digest=hashlib.pbkdf2_hmac("sha256",password.encode(),u["salt"].encode(),180000).hex()
            if not secrets.compare_digest(digest,u["password_hash"]):
                return send_json(self,{"error":"Incorrect email or password."},401)
            token=secrets.token_urlsafe(32); TOKENS[token]=u["id"]
            return send_json(self,{"token":token,"name":u["name"]})
        uid=auth(self)
        if not uid: return send_json(self,{"error":"Please log in first."},401)
        if path == "/api/profile":
            fields=(data.get("age"),data.get("sex"),data.get("height_cm"),data.get("weight_kg"),data.get("activity","moderate"),data.get("goal","maintain"),uid)
            with connect() as c:
                c.execute("""UPDATE profiles SET age=?,sex=?,height_cm=?,weight_kg=?,activity=?,goal=? WHERE user_id=?""",fields)
            return send_json(self,{"ok":True})
        if path == "/api/logs":
            food_id=int(data.get("food_id",0)); grams=float(data.get("grams",0)); meal=data.get("meal","Breakfast")
            if grams<=0 or meal not in ("Breakfast","Lunch","Dinner","Snacks"):
                return send_json(self,{"error":"Enter a positive portion and valid meal."},400)
            with connect() as c:
                f=c.execute("SELECT * FROM foods WHERE id=?",(food_id,)).fetchone()
                if not f: return send_json(self,{"error":"Food not found."},404)
                factor=grams/100
                vals=[uid,food_id,meal,grams,data.get("log_date",time.strftime("%Y-%m-%d")),f["kcal"]*factor,f["protein"]*factor,f["carbs"]*factor,f["fat"]*factor]
                cur=c.execute("""INSERT INTO food_logs(user_id,food_id,meal,grams,log_date,kcal,protein,carbs,fat)
                  VALUES(?,?,?,?,?,?,?,?,?)""",vals)
                log_id=cur.lastrowid
            return send_json(self,{"ok":True,"id":log_id})
        if path == "/api/custom-food":
            name=data.get("name","").strip()
            try:
                with connect() as c:
                    cur=c.execute("INSERT INTO foods(name,kcal,protein,carbs,fat,basis) VALUES(?,?,?,?,?,?)",
                      (name,float(data["kcal"]),float(data["protein"]),float(data["carbs"]),float(data["fat"]),"100 g"))
                return send_json(self,{"ok":True,"id":cur.lastrowid})
            except Exception:
                return send_json(self,{"error":"Could not save food. Check the values and ensure its name is unique."},400)
    def do_DELETE(self):
        path=urlparse(self.path).path; uid=auth(self)
        if not uid: return send_json(self,{"error":"Please log in first."},401)
        if path.startswith("/api/logs/"):
            try: log_id=int(path.rsplit("/",1)[1])
            except: return send_json(self,{"error":"Invalid log id."},400)
            with connect() as c: c.execute("DELETE FROM food_logs WHERE id=? AND user_id=?",(log_id,uid))
            return send_json(self,{"ok":True})
        return send_json(self,{"error":"Not found."},404)

if __name__ == "__main__":
    init_db()
    print("Diet & Calorie Planner running at http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1",8000),Handler).serve_forever()
