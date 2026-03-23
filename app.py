from flask import Flask, render_template, request
from werkzeug.utils import secure_filename
import os
import re
import pdfplumber
from collections import defaultdict
from datetime import datetime

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB max upload

if not os.path.exists(app.config["UPLOAD_FOLDER"]):
    os.makedirs(app.config["UPLOAD_FOLDER"])

ALLOWED_EXTENSIONS = {"pdf"}

# Main skills database
SKILLS_DB = [
    "python", "java", "c", "c++", "sql", "mysql", "postgresql", "mongodb",
    "html", "css", "javascript", "react", "node.js", "flask", "django",
    "fastapi", "git", "github", "linux", "aws", "azure", "docker",
    "kubernetes", "machine learning", "deep learning", "data analysis",
    "power bi", "tableau", "excel", "numpy", "pandas", "matplotlib",
    "seaborn", "nlp", "data visualization", "statistics", "etl",
    "api", "rest api", "cloud", "oop", "dbms"
]

# Skill aliases / synonyms
SKILL_ALIASES = {
    "js": "javascript",
    "node": "node.js",
    "postgres": "postgresql",
    "powerbi": "power bi",
    "ml": "machine learning",
    "dl": "deep learning",
    "nlp": "nlp",
    "py": "python",
    "db": "dbms",
    "oops": "oop",
    "github.com": "github"
}

SECTION_HEADERS = {
    "summary": ["summary", "profile", "objective", "about me"],
    "skills": ["skills", "technical skills", "core skills", "key skills"],
    "experience": ["experience", "work experience", "internship", "employment"],
    "education": ["education", "academic details", "qualification"],
    "projects": ["projects", "academic projects", "personal projects"],
    "certifications": ["certifications", "certificates", "licenses"],
    "achievements": ["achievements", "awards", "accomplishments"]
}

MONTHS = [
    "jan", "january", "feb", "february", "mar", "march", "apr", "april",
    "may", "jun", "june", "jul", "july", "aug", "august", "sep", "september",
    "oct", "october", "nov", "november", "dec", "december"
]


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_pdf(pdf_path):
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception:
        return ""
    return text


def clean_text(text):
    text = text.lower()
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n\n", text)
    return text.strip()


def normalize_skill_word(word):
    word = word.strip().lower()
    return SKILL_ALIASES.get(word, word)


def normalize_text_for_matching(text):
    text = text.lower()
    for alias, original in SKILL_ALIASES.items():
        text = re.sub(rf"\b{re.escape(alias)}\b", original, text)
    return text


def extract_email(text):
    match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else None


def extract_phone(text):
    match = re.search(r"(\+91[-\s]?)?[6-9]\d{9}", text)
    return match.group(0) if match else None


def extract_linkedin(text):
    match = re.search(r"(https?://)?(www\.)?linkedin\.com/[^\s]+", text, re.IGNORECASE)
    return match.group(0) if match else None


def extract_github(text):
    match = re.search(r"(https?://)?(www\.)?github\.com/[^\s]+", text, re.IGNORECASE)
    return match.group(0) if match else None


def split_into_lines(text):
    lines = [line.strip() for line in text.splitlines()]
    return [line for line in lines if line]


def detect_sections(text):
    lines = split_into_lines(text)
    sections = defaultdict(list)
    current_section = "other"

    for line in lines:
        line_lower = line.lower().strip()

        found_section = None
        for sec_name, headers in SECTION_HEADERS.items():
            for header in headers:
                if line_lower == header or line_lower.startswith(header + ":"):
                    found_section = sec_name
                    break
            if found_section:
                break

        if found_section:
            current_section = found_section
            continue

        sections[current_section].append(line)

    return {k: "\n".join(v).strip() for k, v in sections.items()}


def extract_skills(text):
    text = normalize_text_for_matching(text.lower())
    found = set()

    for skill in SKILLS_DB:
        if re.search(rf"\b{re.escape(skill)}\b", text):
            found.add(skill)

    return sorted(found)


def extract_education(text):
    degrees = ["b.e", "btech", "b.tech", "mtech", "m.tech", "bca", "mca",
               "bsc", "b.sc", "msc", "m.sc", "bcom", "mba", "phd", "diploma"]
    text_lower = text.lower()
    found = []

    for degree in degrees:
        if degree in text_lower:
            found.append(degree.upper())

    return sorted(set(found))


def estimate_experience_years(text):
    text_lower = text.lower()

    # Pattern like: 2 years, 3+ years, 1.5 years
    matches = re.findall(r"(\d+(?:\.\d+)?)\+?\s+years?", text_lower)
    years = [float(x) for x in matches] if matches else []

    if years:
        return max(years)

    # Rough date range check: 2022 - 2024
    ranges = re.findall(r"(20\d{2})\s*[-–to]+\s*(20\d{2}|present|current)", text_lower)
    durations = []

    for start, end in ranges:
        start_year = int(start)
        if end in ["present", "current"]:
            end_year = datetime.now().year
        else:
            end_year = int(end)
        if end_year >= start_year:
            durations.append(end_year - start_year)

    return max(durations) if durations else 0


def score_skill_strength(sections):
    skill_scores = defaultdict(int)

    weights = {
        "skills": 2,
        "projects": 3,
        "experience": 4,
        "summary": 1,
        "certifications": 2,
        "other": 1
    }

    for section_name, content in sections.items():
        found_skills = extract_skills(content)
        for skill in found_skills:
            skill_scores[skill] += weights.get(section_name, 1)

    return dict(skill_scores)


def analyze_jd_requirements(jd_text):
    jd_skills = extract_skills(jd_text)
    jd_education = extract_education(jd_text)
    jd_experience = estimate_experience_years(jd_text)

    return {
        "skills": jd_skills,
        "education": jd_education,
        "experience_years": jd_experience
    }


def compute_scores(resume_data, jd_data):
    resume_skills = set(resume_data["skills"])
    jd_skills = set(jd_data["skills"])

    matched_skills = sorted(resume_skills & jd_skills)
    missing_skills = sorted(jd_skills - resume_skills)

    skill_score = int((len(matched_skills) / len(jd_skills)) * 100) if jd_skills else 0

    # Experience score
    required_exp = jd_data["experience_years"]
    candidate_exp = resume_data["experience_years"]
    if required_exp == 0:
        experience_score = 70
    elif candidate_exp >= required_exp:
        experience_score = 100
    elif candidate_exp > 0:
        experience_score = int((candidate_exp / required_exp) * 100)
    else:
        experience_score = 0

    # Education score
    jd_edu = set(jd_data["education"])
    resume_edu = set(resume_data["education"])
    if not jd_edu:
        education_score = 70
    elif jd_edu & resume_edu:
        education_score = 100
    else:
        education_score = 30

    # Project score
    project_text = resume_data["sections"].get("projects", "")
    project_skills = set(extract_skills(project_text))
    if jd_skills:
        project_score = int((len(project_skills & jd_skills) / len(jd_skills)) * 100)
    else:
        project_score = 0

    return {
        "skill_score": min(skill_score, 100),
        "experience_score": min(experience_score, 100),
        "education_score": min(education_score, 100),
        "project_score": min(project_score, 100),
        "matched_skills": matched_skills,
        "missing_skills": missing_skills
    }


def ats_checks(raw_text, resume_data):
    checks = {}
    lines = split_into_lines(raw_text)
    full_text = raw_text.lower()

    checks["has_email"] = bool(resume_data["email"])
    checks["has_phone"] = bool(resume_data["phone"])
    checks["has_linkedin"] = bool(resume_data["linkedin"])
    checks["has_github"] = bool(resume_data["github"])
    checks["has_skills_section"] = "skills" in resume_data["sections"]
    checks["has_education_section"] = "education" in resume_data["sections"]
    checks["has_experience_section"] = "experience" in resume_data["sections"]
    checks["has_projects_section"] = "projects" in resume_data["sections"]
    checks["has_bullets"] = ("•" in raw_text) or ("-" in raw_text)
    checks["reasonable_length"] = 20 <= len(lines) <= 150
    checks["not_image_only"] = len(raw_text.strip()) > 300

    passed = sum(1 for value in checks.values() if value)
    ats_score = int((passed / len(checks)) * 100)

    warnings = []
    if not checks["has_email"]:
        warnings.append("Add a professional email address.")
    if not checks["has_phone"]:
        warnings.append("Add a phone number.")
    if not checks["has_skills_section"]:
        warnings.append("Add a clear Skills section.")
    if not checks["has_experience_section"]:
        warnings.append("Add an Experience or Internship section.")
    if not checks["has_projects_section"]:
        warnings.append("Add a Projects section with tools used.")
    if not checks["reasonable_length"]:
        warnings.append("Resume length may be too short or too long.")
    if not checks["not_image_only"]:
        warnings.append("Resume text could not be extracted properly. Avoid image-only PDF resumes.")

    return ats_score, checks, warnings


def generate_suggestions(resume_data, jd_data, score_data, ats_score, ats_warnings):
    suggestions = []

    if score_data["skill_score"] < 50:
        suggestions.append("Your skill match is low. Add more relevant technical skills only if you truly know them.")

    if score_data["missing_skills"]:
        suggestions.append(
            "Missing important JD skills: " + ", ".join(score_data["missing_skills"][:8])
        )

    if score_data["project_score"] < 50:
        suggestions.append(
            "Your projects do not strongly support the job description. Add project bullets showing tools and outcomes."
        )

    if score_data["experience_score"] < 50:
        suggestions.append(
            "Your resume shows limited relevant experience for this role. Highlight internships, freelance work, or strong academic projects."
        )

    strong_skills = [k for k, v in resume_data["skill_strength"].items() if v >= 4]
    weak_skills = [k for k, v in resume_data["skill_strength"].items() if v <= 2]

    if weak_skills:
        suggestions.append(
            "These skills appear weakly in your resume. Add project or experience evidence: " +
            ", ".join(weak_skills[:6])
        )

    if not resume_data["linkedin"]:
        suggestions.append("Add your LinkedIn profile link.")
    if not resume_data["github"]:
        suggestions.append("Add your GitHub link if you have technical projects.")

    suggestions.extend(ats_warnings)

    if ats_score >= 80 and score_data["skill_score"] >= 70:
        suggestions.append("Your resume is fairly strong. Improve further by adding measurable achievements like percentages, savings, or impact.")

    # Remove duplicates while preserving order
    final_suggestions = []
    seen = set()
    for item in suggestions:
        if item not in seen:
            seen.add(item)
            final_suggestions.append(item)

    return final_suggestions


def calculate_overall_score(score_data, ats_score):
    overall = (
        0.40 * score_data["skill_score"] +
        0.20 * score_data["experience_score"] +
        0.15 * score_data["project_score"] +
        0.10 * score_data["education_score"] +
        0.15 * ats_score
    )
    return int(overall)


@app.route("/", methods=["GET", "POST"])
def index():
    result = None

    if request.method == "POST":
        file = request.files.get("resume")
        job_description = request.form.get("job_description", "").strip()

        if not file or file.filename == "":
            return render_template("index.html", result={"error": "Please upload a resume PDF."})

        if not allowed_file(file.filename):
            return render_template("index.html", result={"error": "Only PDF files are allowed."})

        if not job_description:
            return render_template("index.html", result={"error": "Please paste a job description."})

        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(filepath)

        try:
            raw_text = extract_text_from_pdf(filepath)
            if not raw_text.strip():
                return render_template("index.html", result={"error": "Could not read text from this PDF."})

            cleaned_text = clean_text(raw_text)
            cleaned_jd = clean_text(job_description)

            sections = detect_sections(cleaned_text)

            resume_data = {
                "email": extract_email(raw_text),
                "phone": extract_phone(raw_text),
                "linkedin": extract_linkedin(raw_text),
                "github": extract_github(raw_text),
                "sections": sections,
                "skills": extract_skills(cleaned_text),
                "education": extract_education(sections.get("education", cleaned_text)),
                "experience_years": estimate_experience_years(sections.get("experience", cleaned_text)),
            }

            resume_data["skill_strength"] = score_skill_strength(sections)

            jd_data = analyze_jd_requirements(cleaned_jd)

            score_data = compute_scores(resume_data, jd_data)
            ats_score, ats_checks_data, ats_warnings = ats_checks(raw_text, resume_data)
            suggestions = generate_suggestions(resume_data, jd_data, score_data, ats_score, ats_warnings)
            overall_score = calculate_overall_score(score_data, ats_score)

            strong_evidence_skills = sorted([k for k, v in resume_data["skill_strength"].items() if v >= 4])
            weak_evidence_skills = sorted([k for k, v in resume_data["skill_strength"].items() if v <= 2])

            result = {
                "overall_score": overall_score,
                "ats_score": ats_score,
                "skill_score": score_data["skill_score"],
                "experience_score": score_data["experience_score"],
                "education_score": score_data["education_score"],
                "project_score": score_data["project_score"],
                "matched_skills": score_data["matched_skills"],
                "missing_skills": score_data["missing_skills"],
                "resume_skills": resume_data["skills"],
                "jd_skills": jd_data["skills"],
                "education": resume_data["education"],
                "experience_years": resume_data["experience_years"],
                "email": resume_data["email"],
                "phone": resume_data["phone"],
                "linkedin": resume_data["linkedin"],
                "github": resume_data["github"],
                "strong_evidence_skills": strong_evidence_skills,
                "weak_evidence_skills": weak_evidence_skills,
                "ats_warnings": ats_warnings,
                "suggestions": suggestions
            }

        finally:
            if os.path.exists(filepath):
                os.remove(filepath)

    return render_template("index.html", result=result)


if __name__ == "__main__":
    app.run(debug=True)