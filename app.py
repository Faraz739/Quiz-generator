import json
import os
import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

st.set_page_config(page_title="AI Quiz Generator", page_icon="📝", layout="centered")
st.title("AI Quiz Generator")
st.caption("Generate multiple-choice quizzes from any topic or study notes.")

with st.sidebar:
    st.header("API & Model Settings")
    base_url = st.text_input(
        "API Base URL",
        value=os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1"),
        help="Use https://api.x.ai/v1 for xAI Grok API, or an OpenAI-compatible free-tier endpoint.",
    )
    api_key = st.text_input(
        "API Key",
        value=os.getenv("OPENAI_API_KEY") or os.getenv("XAI_API_KEY") or "",
        type="password",
    )
    model_name = st.text_input(
        "Model Name",
        value=os.getenv("QUIZ_MODEL", "openrouter/free"),
        help="Example xAI models: grok-4.7 or grok-4.20-0309-non-reasoning (billed per token), or a free model ID from your provider.",
    )

topic = st.text_input("Quiz Topic", placeholder="e.g., Power Electronics, World History, Python Basics")
notes = st.text_area(
    "Optional Source Notes",
    placeholder="Paste text here to generate questions specifically from your notes...",
    height=120,
)
col1, col2 = st.columns(2)
with col1:
    num_questions = st.slider("Number of Questions", min_value=1, max_value=10, value=5)
with col2:
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)


def generate_quiz(client: OpenAI, model: str, quiz_topic: str, source_notes: str, count: int, level: str) -> list[dict]:
    prompt = (
        f"Create {count} {level.lower()} multiple-choice quiz questions about '{quiz_topic}'.\n"
        + (f"Base the questions on these notes:\n{source_notes}\n\n" if source_notes.strip() else "")
        + "Return ONLY valid JSON matching this exact schema:\n"
        '{"questions": [{"question": "...", "options": ["A) ...", "B) ...", "C) ...", "D) ..."], '
        '"answer": "A) ...", "explanation": "..."}]}'
    )

    response = client.chat.completions.create(
        model=model,
        temperature=0.4,
        messages=[
            {"role": "system", "content": "You are a precise quiz generator. Output valid JSON only."},
            {"role": "user", "content": prompt},
        ],
    )
    content = (response.choices[0].message.content or "").strip()
    if content.startswith("```"):
        content = content.strip("`").removeprefix("json").strip()
    data = json.loads(content)
    questions = data.get("questions", [])
    if not isinstance(questions, list) or not questions:
        raise ValueError("Model returned no questions.")
    return questions


if st.button("Generate Quiz", type="primary"):
    if not api_key.strip():
        st.error("Please enter an API key in the sidebar.")
    elif not topic.strip() and not notes.strip():
        st.error("Please enter a quiz topic or paste study notes.")
    else:
        try:
            client = OpenAI(api_key=api_key.strip(), base_url=base_url.strip())
            with st.spinner("Generating quiz..."):
                st.session_state["quiz"] = generate_quiz(
                    client=client,
                    model=model_name.strip(),
                    quiz_topic=topic.strip() or "Provided Notes",
                    source_notes=notes,
                    count=num_questions,
                    level=difficulty,
                )
        except Exception as exc:
            st.error(f"Could not generate quiz: {exc}")

quiz = st.session_state.get("quiz")
if quiz:
    st.divider()
    user_answers = {}
    for idx, item in enumerate(quiz, start=1):
        st.subheader(f"Q{idx}. {item['question']}")
        user_answers[idx] = st.radio(
            f"Select an option for Q{idx}",
            options=item["options"],
            key=f"q_{idx}",
            label_visibility="collapsed",
        )

    if st.button("Check Answers"):
        score = 0
        for idx, item in enumerate(quiz, start=1):
            chosen = user_answers.get(idx)
            correct = item["answer"]
            if chosen == correct:
                score += 1
                st.success(f"Q{idx}: Correct ({correct})")
            else:
                st.error(f"Q{idx}: Your answer: {chosen} | Correct: {correct}")
            if item.get("explanation"):
                st.caption(item["explanation"])
        st.info(f"Final Score: {score} / {len(quiz)}")