import json
import os
import re
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("AI Quiz Generator")
st.caption("Powered by Groq API (Free Tier) · Model: openai/gpt-oss-120b")

DEFAULT_MODEL = "openai/gpt-oss-120b"

# Sidebar configuration
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Groq API Key",
        value=os.getenv("GROQ_API_KEY", ""),
        type="password",
        help="Get a free API key from console.groq.com",
    )
    model = st.selectbox(
        "Model",
        options=[
            DEFAULT_MODEL,
            "openai/gpt-oss-20b",
            "llama-3.3-70b-versatile",
        ],
        index=0,
        help="Default is openai/gpt-oss-120b (free-tier rate limits apply)",
    )
    num_questions = st.slider("Number of Questions", min_value=3, max_value=10, value=5)
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)

topic = st.text_input(
    "Enter a quiz topic",
    placeholder="e.g., Python Lists, Machine Learning, World History",
)


def extract_json_array(text: str) -> list:
    """Parse a JSON array from model output, even if wrapped in markdown fences."""
    cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", text.strip())
    match = re.search(r"\[.*\]", cleaned, re.DOTALL)
    payload = match.group(0) if match else cleaned
    data = json.loads(payload)
    if not isinstance(data, list) or not data:
        raise ValueError("Model did not return a non-empty list of questions.")
    return data


def generate_quiz(client: Groq, model_name: str, quiz_topic: str, count: int, level: str) -> list:
    prompt = (
        f"Create {count} multiple-choice quiz questions about '{quiz_topic}' at a '{level}' difficulty level.\n"
        "Return ONLY valid JSON as an array of objects with this exact structure:\n"
        "[\n"
        "  {\n"
        '    "question": "Question text?",\n'
        '    "options": ["Option A", "Option B", "Option C", "Option D"],\n'
        '    "answer": "Option A",\n'
        '    "explanation": "Brief explanation of why this answer is correct."\n'
        "  }\n"
        "]\n"
        "Make sure 'answer' matches one of the strings in 'options' exactly."
    )

    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "You are a precise quiz generator that outputs strict JSON."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.4,
    )
    raw_content = response.choices[0].message.content or ""
    return extract_json_array(raw_content)


if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "submitted" not in st.session_state:
    st.session_state.submitted = False

if st.button("Generate Quiz", type="primary"):
    if not api_key.strip():
        st.error("Please enter your `GROQ_API_KEY` in the sidebar or a `.env` file.")
    elif not topic.strip():
        st.error("Please enter a quiz topic.")
    else:
        with st.spinner(f"Generating quiz with {model}..."):
            try:
                groq_client = Groq(api_key=api_key.strip())
                st.session_state.quiz_data = generate_quiz(
                    groq_client, model, topic.strip(), num_questions, difficulty
                )
                st.session_state.submitted = False
            except Exception as exc:
                st.error(f"Failed to generate quiz: {exc}")

if st.session_state.quiz_data:
    st.divider()
    user_answers = {}

    for idx, item in enumerate(st.session_state.quiz_data):
        q_text = item.get("question", f"Question {idx + 1}")
        options = item.get("options", [])
        st.subheader(f"Q{idx + 1}. {q_text}")
        user_answers[idx] = st.radio(
            "Choose an answer:",
            options=options,
            key=f"q_{idx}",
            index=None,
        )

    if st.button("Submit Answers"):
        st.session_state.submitted = True

    if st.session_state.submitted:
        st.divider()
        score = 0
        total = len(st.session_state.quiz_data)

        for idx, item in enumerate(st.session_state.quiz_data):
            correct = item.get("answer")
            explanation = item.get("explanation", "")
            picked = user_answers.get(idx)

            if picked == correct:
                score += 1
                st.success(f"Q{idx + 1}: Correct! ({correct})")
            else:
                st.error(f"Q{idx + 1}: Your answer: {picked or 'None'} | Correct answer: {correct}")

            if explanation:
                st.caption(f"Explanation: {explanation}")

        st.info(f"Final Score: **{score} / {total}**")
