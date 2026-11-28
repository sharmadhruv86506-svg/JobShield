from flask import Flask, render_template, request

from agent import run_agent
from analyzer import analyze
from ocr import read_image
from pdf_reader import read_pdf
from url_reader import read_url
from verify import check_company

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB


@app.route("/", methods=["GET", "POST"])
def home():
    post = ""
    url = ""
    official = ""
    company = None
    report = None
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
                use_ai = request.form.get("use_ai") == "yes"
                if use_ai:
                    report = run_agent(post, result, company)
            else:
                error = "Please paste the job post text."
    return render_template("index.html", post=post, url=url, result=result,
                           official=official, company=company,
                           report=report, use_ai=use_ai,
                           message=message, error=error)


@app.errorhandler(413)
def too_large(e):
    return render_template("index.html", post="", result=None, message="",
                           error="File is too large. Maximum size is 5 MB."), 413


if __name__ == "__main__":
    app.run(debug=True)