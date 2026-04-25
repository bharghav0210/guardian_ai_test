from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from database import Base, engine, SessionLocal
from models import User, Alert

import io
import csv
import time

# =====================================================
# APP CONFIG
# =====================================================

app = FastAPI(title="Guardian AI", version="3.0")

app.add_middleware(
    SessionMiddleware,
    secret_key="guardian_ai_secret_key_2026"
)

Base.metadata.create_all(bind=engine)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


# =====================================================
# DEFAULT ADMIN CREATION
# =====================================================

def create_default_admin():
    db = SessionLocal()

    admin = db.query(User).filter(
        User.username == "admin"
    ).first()

    if not admin:
        new_admin = User(
            fullname="System Admin",
            email="admin@guardian.ai",
            username="admin",
            password="admin123",
            role="Admin"
        )
        db.add(new_admin)
        db.commit()

    db.close()


create_default_admin()


# =====================================================
# SESSION HELPERS
# =====================================================

TIMEOUT_SECONDS = 60


def is_logged_in(request: Request):
    user = request.session.get("user")
    last_seen = request.session.get("last_seen")

    if not user:
        return False

    if not last_seen:
        return False

    now = time.time()

    if now - last_seen > TIMEOUT_SECONDS:
        request.session.clear()
        return False

    request.session["last_seen"] = now
    return True


def protect(request: Request):
    if not is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    return None


# =====================================================
# HOME
# =====================================================

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# =====================================================
# LOGIN PAGE
# =====================================================

@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={}
    )


# =====================================================
# LOGIN ACTION
# =====================================================

@app.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...)
):
    db = SessionLocal()

    user = db.query(User).filter(
        User.username == username,
        User.password == password
    ).first()

    db.close()

    if user:
        request.session["user"] = user.username
        request.session["role"] = user.role
        request.session["last_seen"] = time.time()

        return RedirectResponse("/dashboard", status_code=302)

    return RedirectResponse("/login", status_code=302)


# =====================================================
# SIGNUP ACTION
# =====================================================

@app.post("/signup")
def signup(
    fullname: str = Form(...),
    email: str = Form(...),
    username: str = Form(...),
    password: str = Form(...)
):
    db = SessionLocal()

    existing = db.query(User).filter(
        User.username == username
    ).first()

    if existing:
        db.close()
        return RedirectResponse("/login", status_code=302)

    user = User(
        fullname=fullname,
        email=email,
        username=username,
        password=password,
        role="Analyst"
    )

    db.add(user)
    db.commit()
    db.close()

    return RedirectResponse("/login", status_code=302)


# =====================================================
# LOGOUT
# =====================================================

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=302)


# =====================================================
# DASHBOARD
# =====================================================

@app.get("/dashboard")
def dashboard(request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()

    total_users = db.query(User).count()
    total_alerts = db.query(Alert).count()

    critical = db.query(Alert).filter(
        Alert.priority == "Critical"
    ).count()

    resolved = db.query(Alert).filter(
        Alert.status == "Resolved"
    ).count()

    db.close()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "username": request.session.get("user"),
            "role": request.session.get("role"),
            "total_users": total_users,
            "total_alerts": total_alerts,
            "critical": critical,
            "resolved": resolved
        }
    )
# =====================================================
# main.py  (PART 2 - Remaining Protected Routes + Exports + APIs)
# APPEND this BELOW dashboard route from PART 1
# =====================================================


# =====================================================
# ALERTS PAGE
# =====================================================

@app.get("/alerts")
def alerts(request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()
    alerts = db.query(Alert).all()
    db.close()

    return templates.TemplateResponse(
        request=request,
        name="alerts.html",
        context={
            "username": request.session.get("user"),
            "alerts": alerts
        }
    )


@app.post("/create-alert")
def create_alert(
    request: Request,
    threat_type: str = Form(...),
    source: str = Form(...),
    priority: str = Form(...),
    status: str = Form(...)
):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()

    new_alert = Alert(
        threat_type=threat_type,
        source=source,
        priority=priority,
        status=status
    )

    db.add(new_alert)
    db.commit()
    db.close()

    return RedirectResponse("/alerts", status_code=302)


# =====================================================
# USERS PAGE
# =====================================================

@app.get("/users")
def users(request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()
    users = db.query(User).all()
    db.close()

    return templates.TemplateResponse(
        request=request,
        name="users.html",
        context={
            "users": users,
            "username": request.session.get("user")
        }
    )


@app.post("/add-user")
def add_user(
    request: Request,
    fullname: str = Form(...),
    email: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form(...)
):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()

    user = User(
        fullname=fullname,
        email=email,
        username=username,
        password=password,
        role=role
    )

    db.add(user)
    db.commit()
    db.close()

    return RedirectResponse("/users", status_code=302)


@app.get("/delete-user/{user_id}")
def delete_user(user_id: int, request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if user:
        db.delete(user)
        db.commit()

    db.close()

    return RedirectResponse("/users", status_code=302)


# =====================================================
# EDIT USER
# =====================================================

@app.get("/edit-user/{user_id}")
def edit_user_page(user_id: int, request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()
    user = db.query(User).filter(User.id == user_id).first()
    db.close()

    return templates.TemplateResponse(
        request=request,
        name="edit_user.html",
        context={"user": user}
    )

@app.post("/update-user/{user_id}")
def update_user(
    user_id: int,
    request: Request,
    fullname: str = Form(...),
    email: str = Form(...),
    username: str = Form(...),
    role: str = Form(...),
    password: str = Form("")
):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if user:
        user.fullname = fullname
        user.email = email
        user.username = username
        user.role = role

        if password.strip() != "":
            user.password = password

        db.commit()

    db.close()

    return RedirectResponse("/users", status_code=302)


# =====================================================
# ANALYTICS PAGE
# =====================================================

@app.get("/analytics")
def analytics(request: Request):

    block = protect(request)
    if block:
        return block

    return templates.TemplateResponse(
        request=request,
        name="analytics.html",
        context={
            "username": request.session.get("user")
        }
    )


# =====================================================
# CSV EXPORT HELPER
# =====================================================

def csv_response(filename: str, rows: list):

    output = io.StringIO()
    writer = csv.writer(output)

    for row in rows:
        writer.writerow(row)

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition":
            f"attachment; filename={filename}"
        }
    )


# =====================================================
# EXPORT ROUTES
# =====================================================

@app.get("/export-users")
def export_users(request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()
    users = db.query(User).all()

    rows = [["ID", "Name", "Email", "Username", "Role"]]

    for u in users:
        rows.append([
            u.id,
            u.fullname,
            u.email,
            u.username,
            u.role
        ])

    db.close()

    return csv_response("guardian_users.csv", rows)


@app.get("/export-alerts")
def export_alerts(request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()
    alerts = db.query(Alert).all()

    rows = [["ID", "Threat", "Source", "Priority", "Status"]]

    for a in alerts:
        rows.append([
            a.id,
            a.threat_type,
            a.source,
            a.priority,
            a.status
        ])

    db.close()

    return csv_response("guardian_alerts.csv", rows)


@app.get("/export-dashboard")
def export_dashboard(request: Request):

    block = protect(request)
    if block:
        return block

    db = SessionLocal()

    rows = [
        ["Metric", "Value"],
        ["Users", db.query(User).count()],
        ["Alerts", db.query(Alert).count()],
        ["Critical",
         db.query(Alert).filter(Alert.priority == "Critical").count()],
        ["Resolved",
         db.query(Alert).filter(Alert.status == "Resolved").count()]
    ]

    db.close()

    return csv_response("dashboard_report.csv", rows)


@app.get("/export-analytics")
def export_analytics(request: Request):

    block = protect(request)
    if block:
        return block

    rows = [
        ["Metric", "Value"],
        ["Detection Accuracy", "99.8%"],
        ["False Positives", "1.2%"],
        ["Response Time", "0.4s"],
        ["Threat Cases", "248"]
    ]

    return csv_response("analytics_report.csv", rows)


# =====================================================
# APIs
# =====================================================

@app.get("/api/fraud-score")
def fraud_score():
    return JSONResponse({
        "risk_score": 94,
        "status": "Medium Risk"
    })


@app.get("/api/threat")
def threat():
    return JSONResponse({
        "threat_level": "High",
        "active_alerts": 8
    })


@app.get("/api/moderation")
def moderation():
    return JSONResponse({
        "flagged_content": 18,
        "safe_content": 1220
    })


# Required for Vercel
app = app