"""Campus360 demo API: in-memory data, heuristic risk model, keyword-retrieval chatbot."""
import math, random, re
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="Campus360 Demo")
rnd = random.Random(360)
SUBJECTS = ["Data Structures", "DBMS", "Operating Systems", "Machine Learning"]
DEPTS = ["CSE", "ECE", "ME"]
NAMES = ["Aarav Sharma", "Isha Verma", "Rohan Das", "Meera Nair", "Kabir Singh", "Ananya Roy",
         "Vikram Patel", "Sana Khan", "Neha Gupta", "Arjun Mehta", "Priya Iyer", "Dev Kumar"]

def attendance_pct(a, t): return round(100 * a / t, 1) if t else 0

def classes_needed(a, t, target=75):
    return max(0, math.ceil((target / 100 * t - a) / (1 - target / 100)))

def risk(pct, trend):
    slope = trend[-1] - trend[0]
    score = (75 - pct) - 0.5 * slope
    if pct < 65 or score > 12: return "High"
    if pct < 75 or score > 0: return "Medium"
    return "Low"

def predict(marks, pct, assign):
    s = round(0.5 * marks + 0.3 * pct + 0.2 * assign)
    cat = "Good" if s >= 80 else "Average" if s >= 60 else "Needs improvement"
    tips = []
    if pct < 75: tips.append("raise attendance above 75%")
    if assign < 70: tips.append("complete pending assignments")
    if marks < 60: tips.append("revise weak subjects with the teacher")
    return {"score": s, "category": cat, "recommendation": ("Focus: " + ", ".join(tips)) if tips else "Keep up the current pace"}

STUDENTS = {}
for i, name in enumerate(NAMES, 1):
    base = rnd.choice([58, 64, 72, 80, 88, 93])
    subj = {s: {"total": 30, "attended": min(30, max(0, round(30 * (base + rnd.randint(-8, 8)) / 100)))} for s in SUBJECTS}
    a = sum(v["attended"] for v in subj.values()); t = sum(v["total"] for v in subj.values())
    pct = attendance_pct(a, t)
    trend = [max(0, min(100, round(pct + rnd.randint(-9, 9) + k * rnd.choice([-3, 0, 3])))) for k in range(4)]
    marks = max(35, min(98, base + rnd.randint(-12, 10)))
    assign = max(30, min(100, base + rnd.randint(-15, 12)))
    STUDENTS[i] = {"id": i, "name": name, "dept": DEPTS[i % 3], "semester": 5, "subjects": subj,
                   "attendance": pct, "attended": a, "total": t, "trend": trend, "marks": marks,
                   "assignments": assign, "risk": risk(pct, trend), "needed": classes_needed(a, t),
                   "prediction": predict(marks, pct, assign)}

NOTICES = [
    {"title": "Exam form last date", "body": "End-semester exam forms must be filled by 20 December 2026 on the student portal."},
    {"title": "Library timing", "body": "Library is open 8 AM to 8 PM on weekdays and 9 AM to 2 PM on Saturdays."},
    {"title": "Scholarship documents", "body": "Bring income certificate, previous marksheet, Aadhaar copy and bank passbook to the accounts office."},
    {"title": "Attendance rule", "body": "Minimum 75% attendance is required in every subject to sit for end-semester exams."},
]
TIMETABLE = [
    {"day": "Mon", "slots": ["Data Structures 9:00", "DBMS 11:00", "ML Lab 2:00"]},
    {"day": "Tue", "slots": ["Operating Systems 9:00", "Machine Learning 11:00"]},
    {"day": "Wed", "slots": ["DBMS 9:00", "Data Structures 11:00", "OS Lab 2:00"]},
    {"day": "Thu", "slots": ["Machine Learning 9:00", "Operating Systems 11:00"]},
    {"day": "Fri", "slots": ["DBMS Lab 9:00", "Data Structures 12:00"]},
]
KB = [
    (["exam", "form", "fill", "last", "date"], NOTICES[0]["body"]),
    (["attendance", "rule", "minimum", "percentage", "shortage"], NOTICES[3]["body"]),
    (["library", "timing", "open", "hours"], NOTICES[1]["body"]),
    (["scholarship", "documents", "document", "required"], NOTICES[2]["body"]),
    (["fee", "fees", "payment"], "Fees can be paid online or at the accounts office, 10 AM to 3 PM on working days."),
]
USERS = {"student1": ("student123", "student", 1), "teacher": ("teacher123", "teacher", 0), "admin": ("admin123", "admin", 0)}

class Login(BaseModel): username: str; password: str
class Chat(BaseModel): q: str

@app.get("/healthz")
def healthz(): return {"status": "ok"}

@app.post("/api/login")
def login(d: Login):
    u = USERS.get(d.username)
    if not u or u[0] != d.password: raise HTTPException(401, "Wrong username or password")
    return {"role": u[1], "student_id": u[2]}

@app.get("/api/student/{sid}")
def student(sid: int):
    s = STUDENTS.get(sid)
    if not s: raise HTTPException(404, "Student not found")
    return {**s, "notices": NOTICES, "timetable": TIMETABLE}

@app.get("/api/teacher")
def teacher():
    rows = sorted(STUDENTS.values(), key=lambda s: s["attendance"])
    return [{k: s[k] for k in ("id", "name", "dept", "attendance", "marks", "risk", "needed")} for s in rows]

@app.get("/api/admin")
def admin():
    dep = {}
    for s in STUDENTS.values(): dep.setdefault(s["dept"], []).append(s["attendance"])
    return {"students": len(STUDENTS), "at_risk": sum(s["risk"] == "High" for s in STUDENTS.values()),
            "avg_attendance": round(sum(s["attendance"] for s in STUDENTS.values()) / len(STUDENTS), 1),
            "dept_attendance": {d: round(sum(v) / len(v), 1) for d, v in dep.items()},
            "risk_counts": {r: sum(s["risk"] == r for s in STUDENTS.values()) for r in ("Low", "Medium", "High")},
            "semester_performance": [{"sem": n, "avg": round(60 + rnd.randint(0, 25))} for n in range(1, 7)]}

@app.post("/api/chat")
def chat(c: Chat):
    words = set(re.findall(r"[a-z]+", c.q.lower()))
    best = max(KB, key=lambda k: len(words & set(k[0])))
    if not words & set(best[0]):
        return {"answer": "I could not find that in the college notices. Try asking about exams, attendance, library, scholarships or fees."}
    return {"answer": best[1]}

app.mount("/assets", StaticFiles(directory="static"), name="assets")

@app.get("/")
def index(): return FileResponse("static/index.html")
