# ai_recommender.py

"""
🎯 AI Job Recommendation Engine
--------------------------------
This module calculates how well a user's profile (CGPA, sentiment, skill)
matches with a particular job role. It uses a simple weighted AI formula 
(simulating a trained ML model) for interpretability and clarity.
"""

import math

# ------------------------------
# 🧠 MAIN AI FUNCTION
# ------------------------------
def predict_job_match(skill, sentiment_score, cgpa):
    """
    Predicts how suitable a job is for a user using CGPA, sentiment, and skills.
    The function returns a score between 0 and 100.
    """

    # Normalize CGPA to a 0–1 scale
    cgpa_norm = min(max(cgpa / 10, 0), 1)

    # Normalize sentiment from (-1, 1) → (0, 1)
    sentiment_norm = (sentiment_score + 1) / 2

    # Give different weights to each feature
    weight_cgpa = 0.5
    weight_sentiment = 0.3
    weight_skill = 0.2

    # Simple skill keyword strength simulation
    tech_skills = [
        "python", "java", "html", "css", "flask", "django",
        "machine learning", "data analysis", "c++", "ai", "cloud", "sql"
    ]
    skill_strength = 1 if skill.lower() in tech_skills else 0.6

    # Weighted AI scoring formula
    match_score = (
        (cgpa_norm * weight_cgpa) +
        (sentiment_norm * weight_sentiment) +
        (skill_strength * weight_skill)
    ) * 100

    # Keep score within range (0–100)
    match_score = round(min(max(match_score, 0), 100), 2)

    return match_score


# ------------------------------
# 🧩 ADVANCED OPTIONAL AI: CATEGORY-BASED RECOMMENDER
# ------------------------------
def get_ai_recommendations(category, sentiment_score):
    """
    Suggests job types based on CGPA category + sentiment positivity.
    """

    positive_mood = sentiment_score > 0

    if category == "9 and above":
        if positive_mood:
            jobs = ["AI Engineer", "Data Scientist", "ML Developer"]
        else:
            jobs = ["Software Engineer", "DevOps Engineer"]
    elif category == "8 to 8.9":
        jobs = ["Full Stack Developer", "Backend Developer", "Research Associate"]
    elif category == "7 to 7.9":
        jobs = ["Web Developer", "Tester", "Software Associate"]
    elif category == "6 to 6.9":
        jobs = ["Technical Support", "Junior Developer", "QA Analyst"]
    else:
        jobs = ["Intern", "Training Assistant", "IT Trainee"]

    # Sentiment fine-tuning — happier users get creative roles
    if positive_mood:
        jobs.append("Product Designer")

    return jobs


# ------------------------------
# 🧪 TEST CODE (for your local testing)
# ------------------------------
if __name__ == "__main__":
    print("🔍 Example Prediction:")
    score = predict_job_match("Python", 0.8, 8.5)
    print(f"Predicted Job Match Score: {score}")

    print("\n🎯 Example Category Recommendation:")
    recs = get_ai_recommendations("8 to 8.9", 0.5)
    for job in recs:
        print("•", job)
