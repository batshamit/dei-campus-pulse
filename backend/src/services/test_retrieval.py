"""Integration test for the two-stage RAG retrieval engine."""

from __future__ import annotations
import logging
from backend.src.services.retrieval import RetrievalEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_retrieval")


def print_results(query: str, role: str, courses: list[str] | None, results: list):
    print(f"\n==================================================")
    print(f"QUERY: '{query}'")
    print(f"ROLE:  {role.upper()} | ENROLLED: {courses}")
    print(f"==================================================")
    if not results:
        print("❌ No matching context retrieved (access restricted or no matches).")
        return
        
    for i, res in enumerate(results):
        print(f"[{i+1}] Score: {res['score']:.4f} | Source: {res['source_type']} ({res['filename']} - Page {res['page_num']})")
        if res['course_code']:
            print(f"    Course Code: {res['course_code']}")
        print(f"    Text: {res['text'][:150]}...")


def main():
    logger.info("Initializing Retrieval Engine Test...")
    engine = RetrievalEngine()

    query = "Hello World PDF rules check"

    # Test 1: Public access
    logger.info("Testing Test 1: Public Session...")
    res_public = engine.retrieve(
        query=query,
        role="public"
    )
    print_results(query, "public", None, res_public)

    # Test 2: Student access (with course match)
    logger.info("Testing Test 2: Student Session (with courses)...")
    res_student = engine.retrieve(
        query=query,
        role="student",
        enrolled_courses=["CS101", "EE102"]
    )
    print_results(query, "student", ["CS101", "EE102"], res_student)

    # Test 3: Student access (with unauthorized mismatch course filter check)
    logger.info("Testing Test 3: Student Session (mismatched course filter)...")
    # Even if we query course materials, since the student is enrolled in ME203,
    # let's make sure it still retrieves the general academic rules.
    res_mismatch = engine.retrieve(
        query=query,
        role="student",
        enrolled_courses=["ME203"]
    )
    print_results(query, "student", ["ME203"], res_mismatch)


if __name__ == "__main__":
    main()
