import os

from dotenv import load_dotenv
from flask import Flask, render_template, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFError, CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from agent import run_agent
from analyzer import analyze
from ocr import read_image
from pdf_reader import read_pdf
from rag import retrieve
from url_reader import read_url
from verify import check_company

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB
# A fixed SECRET_KEY will be added later (needed for login)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY") or os.urandom(32).hex()
# Render sits behind a proxy, so the real visitor address is read from its header
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

csrf = CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app,
                  default_limits=["300 per hour"], storage_uri="memory://")

@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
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
            else:
                error = "Please paste the job post text."
    return render_template("index.html", post=post, url=url, result=result,
                           official=official, company=company,
                           report=report, use_ai=use_ai, guidance=guidance,
                           message=message, error=error)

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
    return error_page("This page has expired. Please refresh the page and try again.", 400)

if __name__ == "__main__":
    app.run(debug=True)