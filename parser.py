# parser.py

import spacy
from pdfminer.high_level import extract_text
from spacy.matcher import PhraseMatcher

# Load English NLP model
nlp = spacy.load("en_core_web_sm")

# A much bigger skill list (expand as needed)
SKILL_KEYWORDS = [
    "python", "java", "c", "c++", "html", "css", "javascript", "sql",
    "flask", "django", "react", "git", "machine learning", "deep learning",
    "data analysis", "artificial intelligence", "nlp", "computer vision",
    "numpy", "pandas", "scikit-learn", "matplotlib", "tensorflow", "pytorch",
    "operating systems", "windows", "ubuntu",
    "ms office", "word", "excel", "powerpoint",
    "figma", "canva", "vs code", "google workspace", "photoshop"
]

# Convert into spaCy PhraseMatcher patterns
matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
patterns = [nlp.make_doc(skill) for skill in SKILL_KEYWORDS]
matcher.add("SKILLS", patterns)

def read_pdf_resume(file_path):
    """Extract raw text from PDF"""
    text = extract_text(file_path)
    return text

def extract_skills(text):
    """Extract skills using PhraseMatcher"""
    doc = nlp(text)
    matches = matcher(doc)

    skills = set()
    for match_id, start, end in matches:
        span = doc[start:end]
        skills.add(span.text)

    return list(skills)
