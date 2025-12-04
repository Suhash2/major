from flask import Flask, render_template, request, redirect, url_for, session
import os, secrets
from textblob import TextBlob
# add near other imports at top of file
from werkzeug.utils import secure_filename
from parser import read_pdf_resume, extract_skills   # you have parser.py uploaded
# (python-docx is imported inside the function to avoid errors on systems missing it)

# Custom imports
from database import (
    register_user, verify_user, save_user_data,
    get_user_category, get_sentiment_history,
    save_sentiment_result, users
)
from scraper import scrape_remote_jobs
from ai_recommender import predict_job_match

# add near top of file
from bson import ObjectId
import datetime

def make_json_safe(doc):
    """
    Convert common BSON types to JSON-friendly Python types in a dict (in-place).
    Returns the same dict with converted fields.
    """
    if not isinstance(doc, dict):
        return doc
    for k, v in list(doc.items()):
        # ObjectId -> str
        if isinstance(v, ObjectId):
            doc[k] = str(v)
        # datetime -> isoformat string
        elif isinstance(v, datetime.datetime):
            doc[k] = v.isoformat()
        # nested dict/list: recurse
        elif isinstance(v, dict):
            doc[k] = make_json_safe(v)
        elif isinstance(v, list):
            new_list = []
            for item in v:
                if isinstance(item, dict):
                    new_list.append(make_json_safe(item))
                elif isinstance(item, ObjectId):
                    new_list.append(str(item))
                elif isinstance(item, datetime.datetime):
                    new_list.append(item.isoformat())
                else:
                    new_list.append(item)
            doc[k] = new_list
    return doc


# ------------------------------
# ⚙️ FLASK APP CONFIGURATION
# ------------------------------
app = Flask(__name__)
app.secret_key = secrets.token_hex(16)

# Folder to save uploaded resumes
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ------------------------------
# 🏠 HOME PAGE
# ------------------------------
@app.route("/")
def home():
    return render_template("front.html")


# ------------------------------
# 🧾 REGISTER PAGE
# ------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        cgpa = request.form["cgpa"]

        success, msg = register_user(name, email, password, cgpa)
        if success:
            return redirect(url_for("login"))
        else:
            return f"<h3>⚠️ {msg}</h3><a href='/register'>Try Again</a>"

    return render_template("register.html")


# ------------------------------
# 🔐 LOGIN PAGE
# ------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        valid, user = verify_user(email, password)
        if valid:
            session["user_email"] = user["email"]
            session["name"] = user["name"]
            session["cgpa"] = user["cgpa"]
            return redirect(url_for("dashboard"))
        else:
            return "<h3>❌ Invalid email or password!</h3><a href='/login'>Try Again</a>"

    return render_template("login.html")


# ------------------------------
# 📊 DASHBOARD PAGE
# ------------------------------
@app.route("/dashboard")
def dashboard():
    if "user_email" not in session:
        return redirect(url_for("login"))

    email = session["user_email"]
    cgpa, category = get_user_category(email)

    # get user's sentiment history from DB (list of dicts)
    history = get_sentiment_history(email) or []

    # sanitize each history item
    safe_history = []
    for item in history:
        if isinstance(item, dict):
            safe_history.append(make_json_safe(item.copy()))
        else:
            safe_history.append(item)

    latest_sentiment = safe_history[0]["sentiment_score"] if safe_history else 0

    # Also fetch the user document and sanitize it (so recommended_jobs doesn't contain ObjectId)
    user_doc = users.find_one({"email": email}) or {}
    safe_user_doc = make_json_safe(user_doc.copy()) if isinstance(user_doc, dict) else user_doc

    # If you prefer to only pass specific fields to template, do that here:
    # recommended_jobs = safe_user_doc.get("recommended_jobs", [])
    # return render_template("dashboard.html", email=email, cgpa=cgpa, category=category,
    #                        sentiment_score=latest_sentiment, history=safe_history, recommended_jobs=recommended_jobs)

    return render_template(
        "dashboard.html",
        email=email,
        cgpa=cgpa,
        category=category,
        sentiment_score=latest_sentiment,
        history=safe_history,
        user=safe_user_doc
    )


# ------------------------------
# 💼 RECOMMENDED JOBS PAGE
# ------------------------------
@app.route("/recommended_jobs")
def recommended_jobs():
    if "user_email" not in session:
        return redirect(url_for("login"))

    email = session["user_email"]
    user = users.find_one({"email": email})

    jobs = user.get("recommended_jobs", []) if user else []

    return render_template("recommended_jobs.html", jobs=jobs)


# ------------------------------
# 🧠 SENTIMENT TEST PAGE
# ------------------------------
@app.route("/sentiment_test")
def sentiment_test():
    return render_template("sentiment_test.html")


# ------------------------------
# 🧠 SENTIMENT SUBMISSION (AI + SAVE JOBS)
# ------------------------------
from statistics import mean
from nltk.sentiment import SentimentIntensityAnalyzer

@app.route("/submit_sentiment", methods=["POST"])
def submit_sentiment():
    # -------------------------------------
    # 1️⃣ COLLECT 10 QUESTIONS
    # -------------------------------------
    answers = []
    for i in range(1, 11):
        txt = request.form.get(f"q{i}", "") or ""
        answers.append(txt.strip())

    # -------------------------------------
    # 2️⃣ SENTIMENT ANALYSIS (VADER FIRST)
    # -------------------------------------
    per_q_scores = []
    method_used = "vader"

    try:
        # Ensure VADER lexicon exists
        try:
            sia = SentimentIntensityAnalyzer()
        except:
            import nltk
            nltk.download("vader_lexicon")
            sia = SentimentIntensityAnalyzer()

        # VADER compound score per question
        for text in answers:
            score = sia.polarity_scores(text).get("compound", 0.0)
            per_q_scores.append(score)

    except Exception:
        # ❌ VADER failed → fallback to TextBlob
        from textblob import TextBlob
        method_used = "textblob"

        try:
            for text in answers:
                score = TextBlob(text).sentiment.polarity
                per_q_scores.append(score)
        except:
            # ❌ Total failure → fallback zeros
            per_q_scores = [0.0] * 10
            method_used = "fallback-zero"

    # -------------------------------------
    # 3️⃣ Weighted Average Sentiment Score
    # -------------------------------------
    weights = [1.0] * 10  # equal weight
    weighted_total = sum(s * w for s, w in zip(per_q_scores, weights))
    sentiment_score = weighted_total / (sum(weights) or 1)

    sentiment_score = float(sentiment_score)  # -1 to +1

    # Convert to percentage for UI
    sentiment_percent = round((sentiment_score + 1) * 50, 2)

    # -------------------------------------
    # 4️⃣ Mood Classification
    # -------------------------------------
    if sentiment_score >= 0.6:
        mood = "Highly Positive"
    elif sentiment_score >= 0.2:
        mood = "Positive"
    elif sentiment_score > -0.2:
        mood = "Neutral"
    elif sentiment_score > -0.6:
        mood = "Slightly Negative"
    else:
        mood = "Negative"

    # -------------------------------------
    # 5️⃣ Fetch User Data
    # -------------------------------------
    email = session.get("user_email")
    cgpa, category = get_user_category(email)

    # -------------------------------------
    # 6️⃣ Fetch jobs (scraper)
    # -------------------------------------
    keyword = category if category else "python"

    try:
        jobs = scrape_remote_jobs(keyword, max_jobs=50, fallback=True)
    except:
        try:
            jobs = scrape_remote_jobs(keyword)
        except:
            jobs = []

    # -------------------------------------
    # 7️⃣ Build Job Recommendations
    # -------------------------------------
    recommendations = []

    for job in jobs[:20]:
        try:
            skill_for_score = answers[0] or category or "general"
            rscore = predict_job_match(skill_for_score, sentiment_score, float(cgpa))

            recommendations.append({
                "title": job.get("title", "Untitled"),
                "company": job.get("company", "Unknown"),
                "score": round(float(rscore), 2),
                "url": job.get("url", "#"),
                "description": job.get("description", "")
            })
        except:
            continue

    # -------------------------------------
    # 8️⃣ Save to DB
    # -------------------------------------
    try:
        save_sentiment_result(email, sentiment_score, mood, category, recommendations)
        users.update_one({"email": email}, {"$set": {"recommended_jobs": recommendations}})
    except:
        app.logger.exception("Could not save sentiment result / recommendations")

    # -------------------------------------
    # 9️⃣ Return Results to UI
    # -------------------------------------
    return render_template(
        "results.html",
        email=email,
        sentiment_score=round(sentiment_score, 3),
        sentiment_percent=sentiment_percent,
        mood=mood,
        method_used=method_used,
        per_question_scores=[round(s, 3) for s in per_q_scores],
        category=category,
        jobs=recommendations
    )


# ------------------------------
# 📤 RESUME UPLOAD PAGE
# ------------------------------
# ------------------------------
# 📤 RESUME UPLOAD PAGE  (REPLACE THIS FUNCTION)
# ------------------------------
@app.route("/upload_resume", methods=["GET", "POST"])
def upload_resume():
    if "user_email" not in session:
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template("upload.html")

    # POST handling
    file = request.files.get("resume")
    if not file or not file.filename:
        return render_template("upload.html", error="⚠️ Please choose a valid file before submitting.")

    # secure filename and save
    filename = secure_filename(file.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    try:
        file.save(filepath)
    except Exception as e:
        app.logger.exception("Failed to save uploaded file: %s", e)
        return render_template("upload.html", error="Failed to save file on server.")

    # extract resume text: prefer parser.read_pdf_resume for PDFs if available
    resume_text = ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    try:
        if ext == "pdf":
            # try parser.read_pdf_resume (from parser.py)
            try:
                resume_text = read_pdf_resume(filepath)
            except Exception:
                # fall back to pdfminer or a safe empty value
                app.logger.exception("parser.read_pdf_resume failed, resume_text empty.")
                resume_text = ""
        elif ext in ("docx", "doc"):
            # lightweight docx extraction using python-docx
            try:
                from docx import Document
                doc = Document(filepath)
                paragraphs = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
                resume_text = "\n".join(paragraphs)
            except Exception:
                app.logger.exception("DOCX extraction failed.")
                resume_text = ""
        else:
            resume_text = ""
    except Exception:
        app.logger.exception("Unexpected error during resume extraction.")
        resume_text = ""

    # optional sentiment from checkbox (upload.html includes input name="use_sentiment")
    use_sentiment = bool(request.form.get("use_sentiment"))
    sentiment_score = 0.0
    if use_sentiment and resume_text:
        try:
            blob = TextBlob(resume_text)
            sentiment_score = blob.sentiment.polarity  # -1..1
        except Exception:
            app.logger.exception("Sentiment analysis failed; using 0.0")
            sentiment_score = 0.0

    # extract skills (if parser.extract_skills exists)
    skills = []
    try:
        if resume_text:
            skills = extract_skills(resume_text)
    except Exception:
        app.logger.exception("Skill extraction failed; continuing without skills.")
        skills = []

    # choose keyword for scraping: prefer first skill, otherwise fallback to user's category or 'python'
    email = session.get("user_email")
    cgpa, category = get_user_category(email)
    keyword = skills[0] if skills else (category if category else "python")

    # scrape jobs
    try:
        jobs = scrape_remote_jobs(keyword, max_jobs=50, fallback=True)
    except TypeError:
        # older signature without kwargs
        try:
            jobs = scrape_remote_jobs(keyword)
        except Exception as e:
            app.logger.exception("Job scraping failed: %s", e)
            jobs = []
    except Exception as e:
        app.logger.exception("Job scraping failed: %s", e)
        jobs = []

    # build recommendations by scoring each job with predict_job_match
    recommendations = []
    for j in (jobs or [])[:20]:  # limit to first 20 for speed
        try:
            # call your existing model; pass a representative skill or fallback to category
            skill_for_score = skills[0] if skills else (category if category else "general")
            score = predict_job_match(skill_for_score, sentiment_score, float(cgpa or 0))
            recommendations.append({
                "title": j.get("title", "Untitled"),
                "company": j.get("company", "Unknown"),
                "score": round(float(score), 2),
                "url": j.get("url", "#"),
                "description": j.get("description", "")
            })
        except Exception:
            app.logger.exception("Failed scoring job; skipping.")
            continue

    # Save user's resume record and update recommended_jobs in users collection
    try:
        # save_user_data(name, skills, jobs) - your helper; keep behavior consistent
        save_user_data(session.get("name", email), skills, recommendations)
    except Exception:
        app.logger.exception("save_user_data failed but continuing.")

    try:
        users.update_one({"email": email}, {"$set": {"recommended_jobs": recommendations}})
    except Exception:
        app.logger.exception("Failed to update users.recommended_jobs in DB.")

    # Redirect to recommended jobs page (that route reads from DB and will show the saved recommendations)
    return render_template("recommended_jobs.html", jobs=recommendations)


# ------------------------------
# 🚪 LOGOUT
# ------------------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------
# 🚀 MAIN ENTRY POINT
# ------------------------------
if __name__ == "__main__":
    app.run(debug=True)