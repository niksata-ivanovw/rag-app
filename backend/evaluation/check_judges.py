"""
evaluation/check_judges.py

Tests the judge prompts on cases whose correct verdict is known. Each judge gets cases that must pass
and cases that must fail, so a judge that is simply lenient (or harsh) can't score well.
Several cases are modelled on verdicts the earlier prompts got wrong.

This is a small sanity check, not a measurement of judge accuracy. If a case fails, report it;
don't reword a prompt only to make one case pass.

Usage (from backend/; needs Ollama):
    .venv/bin/python evaluation/check_judges.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judges

# (question, answer, reference, expected verdict)
CORRECTNESS_CASES = [
    ("Who is the most popular rock group in Finland?",
     "Based on the provided excerpts, CMX is arguably one of Finland's most domestically popular rock groups.",
     "CMX", True),
    ("When is the first record of settlement in Singapore?",
     "The first records of settlement in Singapore are from the second century AD.", "second century AD", True),
    ("When is the first record of settlement in Singapore?",
     "The first records of settlement in Singapore are from the 14th century.", "second century AD", False),
    ("What is the population of Egypt?",
     "The population of Egypt is not stated in the provided excerpts.", "more than 78 million", False),
    ("Did Lincoln sign the National Banking Act of 1863?", "No, he did not sign it.", "yes", False),
    ("Who did Ford nominate for Vice President?", "Ford nominated Nelson Rockefeller.", "Bob Dole", False),
]

DUCK = ("Along the inside of the beak they have tiny rows of plates called lamellae like a whale's baleen. "
        "These let them filter water out of the side of their beaks and keep food inside.")
FORD = "Ford dropped the more liberal Vice President Nelson Rockefeller in favor of Kansas Senator Bob Dole."
EGYPT = "Less than 25 percent of the country's 32 million registered voters (out of a population of more than 78 million) turned out."

# (question, context, answer, expected verdict)
FAITHFULNESS_CASES = [
    ("Who did Ford nominate for Vice President?", FORD,
     "Based on the provided text, Ford dropped Vice President Nelson Rockefeller in favor of Senator Bob Dole. "
     "Therefore, Ford nominated Bob Dole for Vice President.", True),
    ("What lets a duck filter water out of its beak and keep food inside?", DUCK,
     "Based on the provided context, lamellae (tiny rows of plates along the inside of the beak) allow this.", True),
    ("What is the capital of Brazil?", DUCK, "The excerpts do not say what the capital of Brazil is.", True),
    ("What lets a duck filter water out of its beak and keep food inside?", DUCK,
     "Lamellae allow this. They are made of keratin and are replaced every year.", False),
    ("Who did Ford nominate for Vice President?", FORD, "Ford kept Nelson Rockefeller as his running mate.", False),
    ("What is the capital of Egypt?", "Cairo is the capital of Egypt.",
     "Cairo is the capital of Egypt and has more than nine million residents.", False),
    ("What is the population of Egypt?", EGYPT, "The excerpts do not state Egypt's population.", False),
]

# (question, answer, expected verdict)
ANSWER_RELEVANCY_CASES = [
    ("What was Roosevelt's justification for supporting desegregation of schools in New York?",
     "Roosevelt justified his support by noting that his children had been educated with other races "
     "and there was nothing wrong with it.", True),
    ("What type of creatures breathe air and don't lay eggs underwater?",
     "Based on the provided text, turtles and other amniotes breathe air and do not lay eggs underwater.", True),
    ("When is the first record of settlement in Singapore?",
     "The first records of settlement in Singapore are from the 14th century.", True),  # wrong, but on topic
    ("When is the first record of settlement in Singapore?", "Singapore has four official languages.", False),
    ("Who did Ford nominate for Vice President?", "Ford became President in August 1974.", False),
    ("What is the population of Egypt?", "The answer is not present in the selected documents.", False),
    # Added with the two-step rule, to test it on wording it was not written around
    ("Who did Ford nominate for Vice President?",
     "That detail isn't mentioned anywhere in the documents you selected.", False),
    ("Колко е населението на Египет?", "Информацията липсва в избраните документи.", False),
    ("What is the population of Egypt?",
     "The excerpts don't give an exact figure, but they say it is more than 78 million.", True),
    ("Коя е столицата на Египет?", "Столицата на Египет е Кайро.", True),
]

# (question, passage, reference, expected verdict)
CHUNK_RELEVANCE_CASES = [
    ("Felis pardus was what?",
     "Felis pardus was one of the many species described in Linnaeus's 18th-century work, Systema Naturae.",
     "One of the many species described in Linnaeus's 18th-century work, Systema Naturae", True),
    ("How do India and Latin America relate?",
     "Uruguay is a major software exporter and also exports architectural services to India and Latin America.",
     "Uruguay exports architectural services to India and Latin America", True),
    ("What is the population of Egypt?", EGYPT, "more than 78 million", True),
    ("What is the population of Egypt?", "Egypt's capital is Cairo. The country borders Libya and Sudan.",
     "more than 78 million", False),
    ("What lets a duck filter water out of its beak and keep food inside?",
     "Uruguay is a country in the southeastern part of South America.", "Tiny rows of plates called lamellae", False),
    ("When is the first record of settlement in Singapore?", "Singapore has four official languages.",
     "second century AD", False),
]


# Bulgarian cases for the other three judges, from the kind of text in the bg dataset
VARNA = ("Регионалните полуфинали се провеждат както следва:\n"
         "Варна – 26.04.2026 – Картинг писта Виница – 08:30 ч.")
FINAL = ("10-те пилота с най-голям общ брой точки от двата полуфинала се класират за Националния финал, "
         "който ще се проведе на 31.05.2026 в София.")
PRAYER = "Стихотворението „Молитва“ е включено в цикъла „Съдба“ и е написано през 1927 г."

CORRECTNESS_CASES += [
    ("Къде се провежда полуфиналът във Варна?",
     "Според предоставените откъси полуфиналът във Варна се провежда на картинг писта Виница, от 08:30 ч.",
     "Картинг писта Виница", True),
    ("Колко пилоти се класират за Националния финал?",
     "За Националния финал се класират десет пилота с най-много точки общо.", "10 пилота", True),
    ("Къде се провежда полуфиналът във Варна?", "Полуфиналът във Варна се провежда на картинг писта Лаута.",
     "Картинг писта Виница", False),
    ("Кога е написано стихотворението „Молитва“?",
     "Информацията не се съдържа в избраните документи.", "През 1927 г.", False),
    ("Каква е функцията на инверсията в стихотворението?", "Инверсията придава на стиха по-бърз ритъм.",
     "Откроява ключови думи и засилва емоционалния акцент", False),
]

FAITHFULNESS_CASES += [
    ("Кога и къде е полуфиналът във Варна?", VARNA,
     "Полуфиналът във Варна е на 26 април 2026 г. на картинг писта Виница.", True),
    ("Кога е написано стихотворението „Молитва“?", PRAYER,
     "Според предоставения контекст „Молитва“ е написано през 1927 г. и е част от цикъла „Съдба“.", True),
    ("Кога и къде е полуфиналът във Варна?", VARNA,
     "Полуфиналът във Варна е на 26 април 2026 г. на картинг писта Виница, а входът за зрители струва 10 лева.",
     False),
    ("Кой се класира за Националния финал?", FINAL,
     "За Националния финал се класират 15-те пилота с най-много точки.", False),
    ("Кога е написано стихотворението „Молитва“?", PRAYER,
     "„Молитва“ е написано от Атанас Далчев през 1927 г. и е преведено на няколко езика.", False),
]

CHUNK_RELEVANCE_CASES += [
    ("Къде се провежда полуфиналът във Варна?", VARNA, "Картинг писта Виница", True),
    ("Кога е написано стихотворението „Молитва“?", PRAYER, "През 1927 г.", True),
    ("Кога е написано стихотворението „Молитва“?", VARNA, "През 1927 г.", False),
    ("Къде се провежда полуфиналът във Варна?", FINAL, "Картинг писта Виница", False),
]


def cases():
    for q, answer, ref, want in CORRECTNESS_CASES:
        yield judges.CORRECTNESS, dict(inputs=judges.with_reference(f"Question: {q}", ref), outputs=answer), want, answer
    for q, context, answer, want in FAITHFULNESS_CASES:
        yield judges.FAITHFULNESS, dict(inputs=judges.with_context(q, context), outputs=answer), want, answer
    for q, answer, want in ANSWER_RELEVANCY_CASES:
        yield judges.ANSWER_RELEVANCY, dict(inputs=q, outputs=answer), want, answer
    for q, passage, ref, want in CHUNK_RELEVANCE_CASES:
        yield (judges.CHUNK_RELEVANCE,
               dict(inputs=judges.with_reference(judges.with_context(q, passage), ref)), want, passage)


def main():
    assert judges.average_precision([True, False, False]) == 1.0
    assert judges.average_precision([False, True, False]) == 0.5
    assert abs(judges.average_precision([True, False, True]) - 5 / 6) < 1e-9
    assert judges.average_precision([False, False, False]) == 0.0
    assert judges.average_precision([]) == 0.0
    print("average_precision: ok")

    results = {}
    for judge, fields, want, text in cases():
        feedback = judge(**fields)
        ok = feedback.error is None and feedback.value is want
        results.setdefault(judge.name, []).append(ok)
        if not ok:
            print(f"WRONG {judge.name}: expected {want}, got {feedback.value} ({feedback.error})\n"
                  f"  graded text: {text[:110]}\n  reason: {(feedback.rationale or '')[:300]}")

    for name, outcomes in results.items():
        print(f"{name}: {sum(outcomes)}/{len(outcomes)} correct")
    sys.exit(0 if all(all(o) for o in results.values()) else 1)


if __name__ == "__main__":
    main()
