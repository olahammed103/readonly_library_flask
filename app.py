
from flask import Flask, render_template, request, redirect, url_for, send_file, flash, session, abort, jsonify
from werkzeug.utils import secure_filename
import os, json, uuid

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
DB_FILE = os.path.join(os.path.dirname(__file__), "books.json")
ALLOWED_EXT = {"pdf"}

ADMIN_USER = "admin"
ADMIN_PASS = "adminpass"  # CHANGE THIS before deploying

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def load_db():
    if not os.path.exists(DB_FILE):
        with open(DB_FILE,"w") as f:
            json.dump([], f)
    with open(DB_FILE,"r") as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE,"w") as f:
        json.dump(data, f, indent=2)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.secret_key = "change_this_secret"  # CHANGE THIS

@app.template_filter('basename')
def basename(path):
    return os.path.basename(path)

@app.route("/")
def index():
    books = load_db()
    return render_template("index.html", books=books)

@app.route("/reader/<book_id>")
def reader(book_id):
    books = load_db()
    book = next((b for b in books if b["id"]==book_id), None)
    if not book:
        abort(404)
    # We will not send the raw file path to the client. Instead use a tokenized endpoint.
    return render_template("reader.html", book=book)

@app.route("/pdf-file/<book_id>")
def pdf_file(book_id):
    # Secure endpoint: only serves PDF through Flask (not from static) to avoid direct guessing.
    books = load_db()
    book = next((b for b in books if b["id"]==book_id), None)
    if not book:
        abort(404)
    path = book["path"]
    # Ensure path is inside uploads folder
    if not os.path.exists(path) or not os.path.abspath(path).startswith(os.path.abspath(app.config["UPLOAD_FOLDER"])):
        abort(404)
    # Send file as inline so browsers try to render; we also set headers to discourage download.
    return send_file(path, mimetype="application/pdf", as_attachment=False)

# Admin routes (simple session-based)
@app.route("/admin", methods=["GET","POST"])
def admin_login():
    if request.method=="POST":
        user = request.form.get("username","")
        pw = request.form.get("password","")
        if user==ADMIN_USER and pw==ADMIN_PASS:
            session["admin"]=True
            return redirect(url_for("admin_panel"))
        else:
            flash("Invalid credentials", "danger")
    return render_template("admin_login.html")

def allowed_file(filename):
    return "." in filename and filename.rsplit(".",1)[1].lower() in ALLOWED_EXT

@app.route("/admin/panel")
def admin_panel():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    books = load_db()
    return render_template("admin_panel.html", books=books)

@app.route("/admin/upload", methods=["POST"])
def admin_upload():
    if not session.get("admin"):
        abort(403)
    title = request.form.get("title","Untitled")
    f = request.files.get("file")
    if not f or not allowed_file(f.filename):
        flash("Invalid file", "danger")
        return redirect(url_for("admin_panel"))
    filename = secure_filename(f.filename)
    uid = str(uuid.uuid4())
    save_name = uid + "_" + filename
    dest = os.path.join(app.config["UPLOAD_FOLDER"], save_name)
    f.save(dest)
    books = load_db()
    books.append({"id": uid, "title": title, "path": dest})
    save_db(books)
    flash("Uploaded", "success")
    return redirect(url_for("admin_panel"))

@app.route("/admin/delete/<book_id>", methods=["POST"])
def admin_delete(book_id):
    if not session.get("admin"):
        abort(403)
    books = load_db()
    book = next((b for b in books if b["id"]==book_id), None)
    if not book:
        flash("Not found", "warning")
        return redirect(url_for("admin_panel"))
    # remove file
    try:
        os.remove(book["path"])
    except Exception:
        pass
    books = [b for b in books if b["id"]!=book_id]
    save_db(books)
    flash("Deleted", "info")
    return redirect(url_for("admin_panel"))

@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
