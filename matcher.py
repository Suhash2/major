from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

model = SentenceTransformer("all-MiniLM-L6-v2")

def match_resume_to_jobs(resume_text, job_descriptions, top_n=5):
    if not job_descriptions:
        # No jobs found — return empty list safely
        return []

    # Convert all texts to vectors
    resume_embedding = model.encode([resume_text])
    job_embeddings = model.encode(job_descriptions)

    # Calculate similarity
    similarities = cosine_similarity(resume_embedding, job_embeddings)[0]

    results = [(i, score) for i, score in enumerate(similarities)]
    results.sort(key=lambda x: x[1], reverse=True)

    return results[:top_n]
