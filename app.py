from flask import Flask, render_template, request

from analyzer import analyze
from ocr import read_image

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB


@app.route("/", methods=["GET", "POST"])
def home():
    post = ""
    result = None
    message = ""
    error = ""
    if request.method == "POST":
        image = request.files.get("screenshot")
        if image and image.filename:
            post, error = read_image(image)
            if post:
                message = "Text read from screenshot. Check it, correct any mistakes, then click Analyze Post."
        else:
            post = request.form.get("post", "")
            if post.strip():
                result = analyze(post)
            else:
                error = "Please paste text or choose a screenshot."
    return render_template("index.html", post=post, result=result,
                           message=message, error=error)


@app.errorhandler(413)
def too_large(e):
    return render_template("index.html", post="", result=None, message="",
                           error="File is too large. Maximum size is 5 MB."), 413


if __name__ == "__main__":
    app.run(debug=True)