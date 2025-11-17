from pymongo import MongoClient
import pandas as pd
import bcrypt

# ------------------------------
# ⚙️ MongoDB Configuration
# ------------------------------
client = MongoClient("mongodb://localhost:27017/")
db = client["career_compass_db"]

# Collections
users = db["users"]
resumes = db["resumes"]
sentiments = db["sentiments"]

# ------------------------------
# 👤 USER REGISTRATION
# ------------------------------
def register_user(name, email, password, cgpa):
    try:
        # Check if user already exists
        if users.find_one({"email": email}):
            return False, "User already exists!"

        # Hash password before saving
        hashed_pw = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

        users.insert_one({
            "name": name,
            "email": email,
            "password": hashed_pw,
            "cgpa": float(cgpa),
            "skills": [],
            "recommended_jobs": []
        })
        print("✅ New user registered:", email)
        return True, "User registered successfully!"
    except Exception as e:
        return False, str(e)


# ------------------------------
# 🔐 USER LOGIN VERIFICATION
# ------------------------------
def verify_user(email, password):
    user = users.find_one({"email": email})
    if not user:
        return False, None

    # Verify password
    if bcrypt.checkpw(password.encode('utf-8'), user["password"]):
        print("✅ User verified:", email)
        return True, user
    else:
        return False, None


# ------------------------------
# 💾 SAVE USER RESUME DATA
# ------------------------------
def save_user_data(name, skills, jobs):
    data = {
        "name": name,
        "skills": skills,
        "jobs": jobs
    }
    resumes.insert_one(data)
    print("✅ Resume data saved to MongoDB!")


# ------------------------------
# 🎓 GET USER CGPA CATEGORY
# ------------------------------
def get_user_category(email):
    user = users.find_one({"email": email})
    if not user:
        return 0, "Unknown"

    cgpa = float(user.get("cgpa", 0))

    # Categorize based on CGPA
    if cgpa < 6:
        category = "Below 6"
    elif 6 <= cgpa < 7:
        category = "6 to 6.9"
    elif 7 <= cgpa < 8:
        category = "7 to 7.9"
    elif 8 <= cgpa < 9:
        category = "8 to 8.9"
    else:
        category = "9 and above"

    return cgpa, category


# ------------------------------
# 💬 SAVE SENTIMENT RESULTS
# ------------------------------
def save_sentiment_result(email, sentiment_score, mood, category, jobs):
    entry = {
        "email": email,
        "sentiment_score": round(sentiment_score, 2),
        "mood": mood,
        "category": category,
        "jobs": jobs
    }
    sentiments.insert_one(entry)
    print(f"🧠 Sentiment result saved for {email}")


# ------------------------------
# 📊 FETCH SENTIMENT HISTORY
# ------------------------------
def get_sentiment_history(email):
    records = list(sentiments.find({"email": email}).sort("_id", -1))
    return records


# ------------------------------
# 📦 SAVE JOB DATASET (OPTIONAL)
# ------------------------------
def save_job_dataset(file_path):
    """Reads CSV/Excel file and saves job data to MongoDB."""
    try:
        if file_path.endswith(".csv"):
            df = pd.read_csv(file_path)
        elif file_path.endswith(".xlsx") or file_path.endswith(".xls"):
            df = pd.read_excel(file_path)
        else:
            raise ValueError("Unsupported file format! Please upload CSV or Excel only.")

        df.columns = [col.strip().lower() for col in df.columns]
        job_data = df.to_dict(orient="records")

        job_collection = db["job_datasets"]
        job_collection.insert_many(job_data)
        print(f"✅ {len(job_data)} jobs saved into MongoDB!")
        return len(job_data)
    except Exception as e:
        print("❌ Error saving job dataset:", e)
        return 0
