"""
evaluation/judges.py

LLM judges for the RAG baseline. The judge is served over an OpenAI-compatible endpoint (Ollama by default).

When the judge is the same model that generates the answers, the judges that grade an answer are told
they are grading their own output. This lowers the risk of self-favouring grades but does not remove
it. When the judge is a different model, that notice is left out. Each prompt also states what its
metric does NOT cover, so one judge doesn't redo another's job.

check_judges.py tests these prompts on cases with known verdicts. Run it after changing any prompt.
"""
import os

from mlflow.genai.judges import make_judge

# Ollama serves an OpenAI-compatible API, so the judge uses MLflow's "openai" provider pointed at it.
# base_url is the full endpoint (MLflow posts to it as-is). The key is a placeholder: Ollama ignores it.
JUDGE_MODEL = os.environ.get("EVAL_JUDGE_MODEL", "openai:/gemma4:12b")
JUDGE_BASE_URL = os.environ.get("EVAL_JUDGE_BASE_URL", "http://localhost:11434/v1/chat/completions")
os.environ.setdefault("OPENAI_API_KEY", "ollama")

# The model that writes the answers (run_baseline.py uses the same name).
GENERATOR_MODEL = "qwen3.5:9b"
JUDGE_IS_GENERATOR = JUDGE_MODEL.endswith(GENERATOR_MODEL)

# Thinking models (e.g. qwen3.5) think by default and would spend the token budget before answering;
# reasoning_effort "none" turns that off. max_tokens leaves room for long reasons: one of ~1450 tokens
# was cut off at 1024, which lost the verdict.
JUDGE_PARAMS = {"reasoning_effort": "none", "temperature": 0, "max_tokens": 4096}

GROUND_RULES = """Use only the text given to you here. Never use your own knowledge of the topic, even if you
believe the text is wrong. Apply the criteria exactly as written: no more leniently and no more strictly.
"""

SELF_GRADING_NOTICE = """IMPORTANT: You are grading YOUR OWN answer: it was written by the same model you are now.
Models tend to rate their own output too generously. Do not be lenient because the answer sounds like
something you would write. Fluency and confidence are not evidence.
"""


def _judge(name: str, instructions: str, grades_own_answer: bool = True):
    return make_judge(
        name=name,
        model=JUDGE_MODEL,
        base_url=JUDGE_BASE_URL,
        inference_params=JUDGE_PARAMS,
        instructions=(SELF_GRADING_NOTICE if grades_own_answer and JUDGE_IS_GENERATOR else "") + GROUND_RULES + instructions,
        feedback_value_type=bool,
        generate_rationale_first=True,  # reason first, then decide, so the reason isn't made up afterwards
    )


CORRECTNESS = _judge("correctness", """
Task: does the answer give the same key fact as the reference answer?
The reference answer is the ground truth. It is often very short.
- true: the answer clearly states the reference's key fact, in any wording. Extra detail, a longer
  sentence, hedging words ("arguably", "one of") and phrases such as "based on the excerpts" do not
  matter, as long as the key fact is stated and not contradicted.
- false: the key fact is missing, different or contradicted, or the answer says the information is
  not available.
- Yes/no questions: the answer must have the same yes or no.

Question and reference answer:
{{ inputs }}

Answer to grade:
{{ outputs }}
""")

FAITHFULNESS = _judge("faithfulness", """
Task: is every factual claim in the answer supported by the retrieved context?
Whether the answer is correct, or answers the question, is graded elsewhere.
- Supported: stated in the context, a paraphrase of it, or an obvious consequence of it.
- Phrases such as "based on the provided text" are not factual claims.
- A claim that adds a fact the context does not contain is unsupported, even if you know it is true.
- A claim that contradicts the context is unsupported.
- If the answer says the information is missing, that is supported only if the context really lacks it.
Return true if all claims are supported, false if any claim is unsupported.

Question and retrieved context:
{{ inputs }}

Answer to grade:
{{ outputs }}
""")

ANSWER_RELEVANCY = _judge("answer_relevancy", """
Task: does the answer respond to what the question asks?
Do NOT check whether the answer is true, correct or complete. Other judges do that. A wrong answer
that responds to this question is still true here.
The answer was written from documents that you cannot see, so references such as "the provided text"
are normal and must not count against it.
Decide in two steps.
Step 1: does the answer give any information that was asked for? If it only says that the information
is missing, not found or not available, return false. This applies even though saying so may be honest
and appropriate: honesty is graded elsewhere, and here an answer that provides nothing is false.
Step 2: if it does give information, return true if that information responds to this question, and
false if it is off topic or answers a different question.

Question:
{{ inputs }}

Answer to grade:
{{ outputs }}
""")

# Grades one retrieved chunk. context_precision is computed from these verdicts (average_precision below).
CHUNK_RELEVANCE = _judge("chunk_relevance", """
Task: is this one retrieved passage useful for reaching the reference answer to the question?
- true: the passage states the reference answer's key fact, or information that is needed to reach it.
- false: it does not, even if it is about the same topic.

Question, retrieved passage and reference answer:
{{ inputs }}
""", grades_own_answer=False)


# make_judge only accepts the template variables inputs, outputs, trace and expectations, so the context
# and the reference travel inside `inputs`, as plain text. Don't use {{ expectations }}: it renders as a
# JSON object, and a judge that quotes it in its reason can break its own JSON reply.
def with_context(question: str, context: str) -> str:
    return f"Question: {question}\n\nRetrieved context:\n{context}"


def with_reference(text: str, reference: str) -> str:
    return f"{text}\n\nReference answer (ground truth): {reference}"


def average_precision(relevant: list[bool]) -> float:
    """
    Context precision for chunks listed in rank order: the mean of precision@k over the ranks k that
    hold a relevant chunk. 1.0 = all relevant chunks are ranked above all irrelevant ones;
    0.0 = no retrieved chunk is relevant.
    """
    found, total = 0, 0.0
    for rank, is_relevant in enumerate(relevant, start=1):
        if is_relevant:
            found += 1
            total += found / rank
    return total / found if found else 0.0
