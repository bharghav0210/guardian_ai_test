# =========================
# main.py
# =========================

from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from database import Base, engine, SessionLocal
from models import User, Alert

import io
import csv

# -------------------------------------------------
# APP CONFIG
# -------------------------------------------------

app = FastAPI(
    title="Guardian AI",
    version="2.0.0"
)

Base.metadata.create_all(bind=engine)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


# -------------------------------------------------
# HOME
# -------------------------------------------------

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# -------------------------------------------------
# CONTACT / DEMO
# -------------------------------------------------

@app.get("/contact")
def contact(request: Request):
    success = request.query_params.get("success")

    return templates.TemplateResponse(
    request=request,
    name="contact.html",
    context={"success": success}
)


@app.get("/demo")
def demo():
    return RedirectResponse("/contact", status_code=302)


@app.post("/contact")
def submit_contact(
    name: str = Form(...),
    email: str = Form(...),
    company: str = Form(...),
    phone: str = Form(...),
    message: str = Form(...)
):
    print("Lead:", name, email, company, phone, message)

    return RedirectResponse(
        "/contact?success=1",
        status_code=302
    )


# -------------------------------------------------
# LOGIN
# -------------------------------------------------

@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
    request=request,
    name="login.html",
    context={}
)


@app.post("/login")
def login(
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
        return RedirectResponse("/dashboard", status_code=302)

    return RedirectResponse("/login", status_code=302)


# -------------------------------------------------
# SIGNUP
# -------------------------------------------------

@app.post("/signup")
def signup(
    fullname: str = Form(...),
    email: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form("Analyst")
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
        role=role
    )

    db.add(user)
    db.commit()
    db.close()

    return RedirectResponse("/login", status_code=302)


# -------------------------------------------------
# DASHBOARD
# -------------------------------------------------

@app.get("/dashboard")
def dashboard(request: Request):
    db = SessionLocal()

    total_users = db.query(User).count()
    total_alerts = db.query(Alert).count()
    critical = db.query(Alert).filter(Alert.priority == "Critical").count()
    resolved = db.query(Alert).filter(Alert.status == "Resolved").count()

    db.close()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "total_users": total_users,
            "total_alerts": total_alerts,
            "critical": critical,
            "resolved": resolved
        }
    )


# -------------------------------------------------
# ALERTS
# -------------------------------------------------

@app.get("/alerts")
def alerts(request: Request):
    db = SessionLocal()
    alerts = db.query(Alert).all()
    db.close()

    return templates.TemplateResponse(
        request=request,
        name="alerts.html",
        context={"alerts": alerts}
    )


@app.post("/create-alert")
def create_alert(
    threat_type: str = Form(...),
    source: str = Form(...),
    priority: str = Form(...),
    status: str = Form(...)
):
    db = SessionLocal()

    alert = Alert(
        threat_type=threat_type,
        source=source,
        priority=priority,
        status=status
    )

    db.add(alert)
    db.commit()
    db.close()

    return RedirectResponse("/alerts", status_code=302)


# -------------------------------------------------
# USERS
# -------------------------------------------------

@app.get("/users")
def users(request: Request):
    db = SessionLocal()
    users = db.query(User).all()
    db.close()

    return templates.TemplateResponse(
        request=request,
        name="users.html",
        context={"users": users}
    )


@app.post("/add-user")
def add_user(
    fullname: str = Form(...),
    email: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form(...)
):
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
def delete_user(user_id: int):
    db = SessionLocal()

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if user:
        db.delete(user)
        db.commit()

    db.close()

    return RedirectResponse("/users", status_code=302)

# ===============================
# EDIT USER PAGE
# ===============================

@app.get("/edit-user/{user_id}")
def edit_user_page(user_id: int, request: Request):
    db = SessionLocal()

    user = db.query(User).filter(User.id == user_id).first()

    db.close()

    return templates.TemplateResponse(
        request=request,
        name="edit_user.html",
        context={"user": user}
    )


# ===============================
# UPDATE USER
# ===============================

@app.post("/update-user/{user_id}")
def update_user(
    user_id: int,
    fullname: str = Form(...),
    email: str = Form(...),
    username: str = Form(...),
    role: str = Form(...),
    password: str = Form("")
):
    db = SessionLocal()

    user = db.query(User).filter(User.id == user_id).first()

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

# -------------------------------------------------
# ANALYTICS
# -------------------------------------------------

@app.get("/analytics")
def analytics(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="analytics.html",
        context={}
    )


# -------------------------------------------------
# EXPORT FUNCTIONS
# -------------------------------------------------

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


@app.get("/export-alerts")
def export_alerts():
    db = SessionLocal()
    alerts = db.query(Alert).all()

    rows = [["ID", "Threat Type", "Source", "Priority", "Status"]]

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


@app.get("/export-users")
def export_users():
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


@app.get("/export-dashboard")
def export_dashboard():
    db = SessionLocal()

    rows = [
        ["Metric", "Value"],
        ["Total Users", db.query(User).count()],
        ["Total Alerts", db.query(Alert).count()],
        ["Critical Alerts",
         db.query(Alert).filter(Alert.priority == "Critical").count()],
        ["Resolved Alerts",
         db.query(Alert).filter(Alert.status == "Resolved").count()]
    ]

    db.close()

    return csv_response("dashboard_report.csv", rows)


@app.get("/export-analytics")
def export_analytics():
    rows = [
        ["Metric", "Value"],
        ["Detection Accuracy", "99.8%"],
        ["False Positives", "1.2%"],
        ["Response Time", "0.4s"],
        ["Threat Cases", "248"]
    ]

    return csv_response("analytics_report.csv", rows)


# -------------------------------------------------
# APIs
# -------------------------------------------------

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
app = app