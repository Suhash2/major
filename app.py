from flask import Flask, render_template, request, redirect, url_for, session
import os, secrets
from textblob import TextBlob

# Custom imports
from database import (
    register_user, verify_user, save_user_data,
    get_user_category, get_sentiment_history,
    save_sentiment_result, users
)
from scraper import scrape_remote_jobs
from ai_recommender import predict_job_match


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
    history = get_sentiment_history(email)
    latest_sentiment = history[0]["sentiment_score"] if history else 0

    return render_template(
        "dashboard.html",
        email=email,
        cgpa=cgpa,
        category=category,
        sentiment_score=latest_sentiment,
        history=history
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
@app.route("/submit_sentiment", methods=["POST"])
def submit_sentiment():
    q1 = request.form.get("q1")
    q2 = request.form.get("q2")
    q3 = request.form.get("q3")

    combined_text = f"{q1} {q2} {q3}"

    # Sentiment analysis
    blob = TextBlob(combined_text)
    sentiment_score = blob.sentiment.polarity  # -1 to +1

    # Mood classification
    if sentiment_score > 0.5:
        mood = "Highly Positive"
    elif sentiment_score > 0:
        mood = "Positive"
    elif sentiment_score == 0:
        mood = "Neutral"
    else:
        mood = "Negative"

    # User info
    email = session.get("user_email", "unknown")
    cgpa, category = get_user_category(email)

    # Fetch jobs related to category or skill
    jobs = scrape_remote_jobs(category)
    recommendations = []

    for job in jobs[:5]:
        score = predict_job_match(category, sentiment_score, cgpa)
        recommendations.append({
            "title": job.get("title", "Untitled"),
            "company": job.get("company", "Unknown"),
            "score": round(score, 2),
            "url": job.get("url", "#")
        })

    # Save sentiment + jobs in DB
    save_sentiment_result(email, sentiment_score, mood, category, recommendations)

    # Also update user’s recommended jobs directly
    users.update_one(
        {"email": email},
        {"$set": {"recommended_jobs": recommendations}}
    )

    return render_template(
        "results.html",
        email=email,
        sentiment_score=round(sentiment_score, 2),
        mood=mood,
        category=category,
        jobs=recommendations
    )


# ------------------------------
# 📤 RESUME UPLOAD PAGE
# ------------------------------
@app.route("/upload_resume", methods=["GET", "POST"])
def upload_resume():
    if "user_email" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        file = request.files.get("resume")
        if file and file.filename:
            filename = file.filename
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)
            save_user_data(filename, [], [])
            return f"✅ Resume <b>{filename}</b> uploaded successfully!<br><a href='/dashboard'>⬅ Back to Dashboard</a>"
        else:
            return "⚠️ Please choose a valid file before submitting."

    return render_template("upload.html")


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
