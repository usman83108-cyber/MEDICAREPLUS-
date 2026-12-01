import os, uuid
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from backend.database import get_db, init_db
from backend.auth import hash_password, verify_password, login_required
from backend.reminder import record_dose
from backend.refill import get_low_stock_medicines
from backend.prescription_ocr import allowed_file, extract_text

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__, template_folder=PUBLIC_DIR, static_folder=PUBLIC_DIR, static_url_path="/static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "development-only-change-this")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
init_db()

def user_row():
    if "user_id" not in session: return None
    with get_db() as con:
        return con.execute("SELECT id,name,email,language FROM users WHERE id=?", (session["user_id"],)).fetchone()

@app.route("/")
def home():
    if "user_id" in session: return redirect(url_for("dashboard"))
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        if not name or not email or len(password)<8:
            flash("Enter your name, a valid email and a password of at least 8 characters.","error")
            return render_template("register.html", mode="register")
        try:
            with get_db() as con:
                con.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",(name,email,hash_password(password)))
            flash("Account created. Please sign in.","success")
            return redirect(url_for("login"))
        except Exception as exc:
            if "UNIQUE" in str(exc):
                flash("An account with that email already exists.","error")
            else: raise
    return render_template("register.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        with get_db() as con:
            user=con.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if user and verify_password(password,user["password_hash"]):
            session.clear()
            session["user_id"]=user["id"]
            session["user_name"]=user["name"]
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.","error")
    return render_template("login.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    uid=session["user_id"]; today=date.today().isoformat()
    with get_db() as con:
        meds=con.execute("SELECT * FROM medicines WHERE user_id=? AND active=1 ORDER BY name",(uid,)).fetchall()
        taken=con.execute("SELECT COUNT(*) FROM dose_logs WHERE user_id=? AND substr(scheduled_time,1,10)=? AND status='taken'",(uid,today)).fetchone()[0]
        logs=con.execute("SELECT d.*,m.name AS medicine_name FROM dose_logs d JOIN medicines m ON m.id=d.medicine_id WHERE d.user_id=? ORDER BY d.logged_at DESC LIMIT 8",(uid,)).fetchall()
        rx_count=con.execute("SELECT COUNT(*) FROM prescriptions WHERE user_id=?",(uid,)).fetchone()[0]
        low_stock=get_low_stock_medicines(con,uid)
    return render_template("dashboard.html",user=user_row(),meds=meds,taken=taken,low_stock=low_stock,logs=logs,rx_count=rx_count)

@app.route("/medicines", methods=["GET","POST"])
@login_required
def medicines():
    uid=session["user_id"]
    if request.method=="POST":
        name=request.form.get("name","").strip(); dosage=request.form.get("dosage","").strip()
        frequency=request.form.get("frequency","Daily")
        times=",".join(x.strip() for x in request.form.get("times","08:00").split(",") if x.strip())
        try:
            stock=max(0,int(request.form.get("stock",0) or 0)); threshold=max(0,int(request.form.get("threshold",5) or 0))
        except ValueError:
            flash("Stock and threshold must be whole numbers.","error"); return redirect(url_for("medicines"))
        instructions=request.form.get("instructions","").strip()
        if not name or not dosage or not times: flash("Medicine name, dosage and reminder time are required.","error")
        else:
            with get_db() as con:
                con.execute("INSERT INTO medicines(user_id,name,dosage,frequency,times,stock,refill_threshold,instructions) VALUES(?,?,?,?,?,?,?,?)",(uid,name,dosage,frequency,times,stock,threshold,instructions))
            flash("Medicine added.","success")
        return redirect(url_for("medicines"))
    with get_db() as con: meds=con.execute("SELECT * FROM medicines WHERE user_id=? ORDER BY active DESC,name",(uid,)).fetchall()
    return render_template("medicines.html",user=user_row(),meds=meds)

@app.route("/medicines/<int:mid>/delete",methods=["POST"])
@login_required
def delete_medicine(mid):
    with get_db() as con: con.execute("DELETE FROM medicines WHERE id=? AND user_id=?",(mid,session["user_id"]))
    flash("Medicine removed.","success"); return redirect(url_for("medicines"))

@app.route("/medicines/<int:mid>/stock",methods=["POST"])
@login_required
def update_stock(mid):
    try: stock=max(0,int(request.form.get("stock",0)))
    except ValueError: stock=0
    with get_db() as con: con.execute("UPDATE medicines SET stock=? WHERE id=? AND user_id=?",(stock,mid,session["user_id"]))
    flash("Stock updated.","success"); return redirect(url_for("medicines"))

@app.route("/log-dose",methods=["POST"])
@login_required
def log_dose():
    data=request.get_json(silent=True) or {}
    try: mid=int(data.get("medicine_id"))
    except (TypeError,ValueError): return jsonify(ok=False,error="Invalid medicine"),400
    try:
        with get_db() as con: record_dose(con,session["user_id"],mid,data.get("status"),data.get("scheduled_time"))
    except ValueError as e: return jsonify(ok=False,error=str(e)),400
    except LookupError as e: return jsonify(ok=False,error=str(e)),404
    return jsonify(ok=True)

@app.route("/reminders")
@login_required
def reminders():
    with get_db() as con:
        meds=con.execute("SELECT * FROM medicines WHERE user_id=? AND active=1 ORDER BY name",(session["user_id"],)).fetchall()
        logs=con.execute("SELECT d.*,m.name AS medicine_name FROM dose_logs d JOIN medicines m ON m.id=d.medicine_id WHERE d.user_id=? ORDER BY d.logged_at DESC LIMIT 30",(session["user_id"],)).fetchall()
    return render_template("reminders.html",user=user_row(),meds=meds,logs=logs)

@app.route("/prescriptions",methods=["GET","POST"])
@login_required
def prescriptions():
    if request.method=="POST":
        file=request.files.get("prescription")
        if not file or not file.filename: flash("Choose an image or PDF first.","error"); return redirect(url_for("prescriptions"))
        original=secure_filename(file.filename)
        if not allowed_file(original): flash("Only PNG, JPG, JPEG and PDF files are accepted.","error"); return redirect(url_for("prescriptions"))
        stored=uuid.uuid4().hex+"."+original.rsplit(".",1)[1].lower()
        filepath=os.path.join(UPLOAD_DIR,stored); file.save(filepath)
        extracted=extract_text(filepath)
        with get_db() as con:
            con.execute("INSERT INTO prescriptions(user_id,filename,original_name,extracted_text) VALUES(?,?,?,?)",(session["user_id"],stored,original,extracted))
        flash("Prescription uploaded. Verify extracted text against the original document.","success")
        return redirect(url_for("prescriptions"))
    with get_db() as con: items=con.execute("SELECT * FROM prescriptions WHERE user_id=? ORDER BY uploaded_at DESC",(session["user_id"],)).fetchall()
    return render_template("prescriptions.html",user=user_row(),items=items)

@app.route("/uploads/<filename>")
@login_required
def uploaded_file(filename):
    with get_db() as con: owned=con.execute("SELECT id FROM prescriptions WHERE user_id=? AND filename=?",(session["user_id"],filename)).fetchone()
    if not owned: return "Not found",404
    return send_from_directory(UPLOAD_DIR,filename,as_attachment=True)

@app.route("/refill")
@login_required
def refill():
    with get_db() as con: meds=get_low_stock_medicines(con,session["user_id"])
    return render_template("refill.html",user=user_row(),meds=meds)

@app.route("/family")
@login_required
def family():
    with get_db() as con:
        meds=con.execute("SELECT * FROM medicines WHERE user_id=? AND active=1",(session["user_id"],)).fetchall()
        logs=con.execute("SELECT d.*,m.name AS medicine_name FROM dose_logs d JOIN medicines m ON m.id=d.medicine_id WHERE d.user_id=? ORDER BY d.logged_at DESC LIMIT 20",(session["user_id"],)).fetchall()
    return render_template("family.html",user=user_row(),meds=meds,logs=logs)

@app.route("/reports")
@login_required
def reports():
    with get_db() as con:
        rows=con.execute("SELECT status,COUNT(*) AS total FROM dose_logs WHERE user_id=? GROUP BY status",(session["user_id"],)).fetchall()
        logs=con.execute("SELECT substr(scheduled_time,1,10) AS day,status,COUNT(*) AS total FROM dose_logs WHERE user_id=? GROUP BY day,status ORDER BY day DESC LIMIT 21",(session["user_id"],)).fetchall()
    counts={r["status"]:r["total"] for r in rows}; total=sum(counts.values())
    rate=round(counts.get("taken",0)*100/total) if total else 0
    return render_template("reports.html",user=user_row(),counts=counts,total=total,rate=rate,logs=logs)

@app.route("/settings",methods=["GET","POST"])
@login_required
def settings():
    if request.method=="POST":
        lang=request.form.get("language","en")
        if lang not in ("en","hi","ml"): lang="en"
        with get_db() as con: con.execute("UPDATE users SET language=? WHERE id=?",(lang,session["user_id"]))
        flash("Language preference saved.","success"); return redirect(url_for("settings"))
    return render_template("settings.html",user=user_row())

@app.errorhandler(413)
def too_large(_):
    flash("File is too large. Maximum upload size is 5 MB.","error")
    return redirect(url_for("prescriptions"))

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)),debug=False)
