import os
import re

from dotenv import load_dotenv
from flask import (Flask, Response, redirect, render_template, request, session,
                   url_for)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

from agent import run_agent
from analyzer import analyze
import db
from ocr import read_image
from pdf_reader import read_pdf
from rag import retrieve
from report_pdf import build_pdf
from url_reader import read_url
from verify import check_company

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB
# SECRET_KEY signs the login cookie. Set a fixed one in .env and on Render.
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY") or os.urandom(32).hex()
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# Render sets the RENDER variable, and it serves the site over https
app.config["SESSION_COOKIE_SECURE"] = bool(os.getenv("RENDER"))
# The cookie is SameSite=Lax, so the extra Referer check is not needed
app.config["WTF_CSRF_SSL_STRICT"] = False
# Render sits behind a proxy, so the real visitor address is read from its header
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

csrf = CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app,
                  default_limits=["300 per hour"], storage_uri="memory://")


db.init_db()

USERNAME_RULE = re.compile(r"^[a-z0-9_]{3,30}$")


@app.context_processor
def inject_user():
    return {"username": session.get("username")}


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; form-action 'self'")
    return response


@app.route("/", methods=["GET", "POST"])
@limiter.limit("20 per minute", methods=["POST"])
def home():
    post = ""
    url = ""
    official = ""
    company = None
    report = None
    guidance = []
    use_ai = False
    result = None
    message = ""
    error = ""
    if request.method == "POST":
        upload = request.files.get("upload")
        if upload and upload.filename:
            if upload.filename.lower().endswith(".pdf"):
                post, error, note = read_pdf(upload)
            else:
                post, error = read_image(upload)
                note = ""
            if post:
                message = "Text read from file. Check it, correct any mistakes, then click Analyze Post." + note
        elif "url" in request.form:
            url = request.form.get("url", "").strip()
            if url:
                post, error, note = read_url(url)
                if post:
                    message = "Text read from link. Check it, correct any mistakes, then click Analyze Post." + note
            else:
                error = "Please enter a link."
        else:
            post = request.form.get("post", "")
            if post.strip():
                result = analyze(post)
                official = request.form.get("official", "").strip()
                company = check_company(post, official)
                guidance = retrieve(post, result, company)
                use_ai = request.form.get("use_ai") == "yes"
                if use_ai:
                    report = run_agent(post, result, company, guidance)
                if session.get("user_id"):
                    db.add_scan(session["user_id"], result, company, post)
            else:
                error = "Please paste the job post text."
    return render_template("index.html", post=post, url=url, result=result,
                           official=official, company=company,
                           report=report, use_ai=use_ai, guidance=guidance,
                           message=message, error=error)


def start_session(user_id, name):
    session.clear()
    session["user_id"] = user_id
    session["username"] = name


@app.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def register():
    error = ""
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        if not USERNAME_RULE.match(name):
            error = "Username must be 3 to 30 characters: letters, numbers or underscore."
        elif len(password) < 8 or len(password) > 100:
            error = "Password must be 8 to 100 characters."
        else:
            user_id = db.create_user(name, generate_password_hash(password))
            if user_id is None:
                error = "This username is already taken."
            else:
                start_session(user_id, name)
                return redirect(url_for("home"))
    return render_template("auth.html", mode="register", error=error)


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def login():
    error = ""
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        user = db.get_user(name)
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            start_session(user["id"], user["username"])
            return redirect(url_for("home"))
        # Same message for a wrong username and a wrong password
        error = "Wrong username or password."
    return render_template("auth.html", mode="login", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/history")
def history():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template("history.html", scans=db.list_scans(session["user_id"]))


@app.route("/history/<int:scan_id>/delete", methods=["POST"])
def delete_history(scan_id):
    if session.get("user_id"):
        db.delete_scan(session["user_id"], scan_id)
    return redirect(url_for("history"))


@app.route("/report.pdf", methods=["POST"])
def report_pdf():
    # The page is analysed again here, so the PDF always matches the shown result
    post = request.form.get("post", "")[:20000]
    if not post.strip():
        return error_page("Nothing to put in the report.", 400)
    result = analyze(post)
    company = check_company(post, request.form.get("official", "").strip()[:200])
    guidance = retrieve(post, result, company)
    ai = {"summary": request.form.get("ai_summary", "")[:1500],
          "next_steps": [s[:300] for s in request.form.getlist("ai_step")[:3]]}
    pdf = build_pdf(post, result, company, guidance, ai)
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=jobshield-report.pdf"})


def error_page(text, code):
    return render_template("index.html", post="", result=None, message="",
                           error=text), code


@app.errorhandler(413)
def too_large(e):
    return error_page("File is too large. Maximum size is 5 MB.", 413)


@app.errorhandler(429)
def too_many(e):
    return error_page("Too many requests. Please wait a minute and try again.", 429)


@app.errorhandler(CSRFError)
def bad_token(e):
    # e.description tells the exact reason, which helps to find problems
    return error_page("This page has expired. Please refresh the page and try again. "
                      f"({getattr(e, 'description', '')})", 400)


if __name__ == "__main__":
    app.run(debug=True)