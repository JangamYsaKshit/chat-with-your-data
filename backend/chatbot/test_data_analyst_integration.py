
import pytest

from backend.chatbot.data_analyst import analyze_dataset_question


# =====================================================
# TEST CONFIGURATION
# =====================================================

DATASET_ID = 6
USER_ID = 1

USER_QUESTION = "What is the total revenue?"


# =====================================================
# TEST 1: COMPLETE DATA ANALYST PIPELINE
# =====================================================

@pytest.mark.integration
def test_complete_data_analyst_pipeline():

    result = analyze_dataset_question(
        dataset_id=DATASET_ID,
        user_id=USER_ID,
        user_question=USER_QUESTION
    )

    # Check overall success
    assert result["success"] is True

    # Check generated SQL
    assert isinstance(result["sql"], str)
    assert result["sql"].strip()

    # Check SQL explanation
    assert isinstance(result["sql_explanation"], str)
    assert result["sql_explanation"].strip()

    # Check database results
    assert result["results"]["success"] is True
    assert isinstance(result["results"]["columns"], list)
    assert isinstance(result["results"]["rows"], list)

    # Check AI answer
    assert isinstance(result["answer"], str)
    assert result["answer"].strip()

    # Check conversation ID
    assert isinstance(result["conversation_id"], int)

    print("\n========== COMPLETE PIPELINE TEST ==========")
    print("Conversation ID:", result["conversation_id"])
    print("Generated SQL:", result["sql"])
    print("SQL Explanation:", result["sql_explanation"])
    print("Database Results:", result["results"])
    print("AI Answer:", result["answer"])
    print("============================================")


# =====================================================
# TEST 2: REJECT EMPTY QUESTION
# =====================================================

@pytest.mark.integration
def test_pipeline_rejects_empty_question():

    with pytest.raises(ValueError):

        analyze_dataset_question(
            dataset_id=DATASET_ID,
            user_id=USER_ID,
            user_question=""
        )


# =====================================================
# TEST 3: REJECT INVALID DATASET
# =====================================================

@pytest.mark.integration
def test_pipeline_rejects_invalid_dataset():

    with pytest.raises(ValueError):

        analyze_dataset_question(
            dataset_id=999999,
            user_id=USER_ID,
            user_question=USER_QUESTION
        )


# =====================================================
# TEST 4: FOLLOW-UP QUESTION
# =====================================================

@pytest.mark.integration
def test_follow_up_question_uses_conversation_history():

    # First question
    first_result = analyze_dataset_question(
        dataset_id=DATASET_ID,
        user_id=USER_ID,
        user_question="What is the total revenue?"
    )

    assert first_result["success"] is True

    conversation_id = first_result["conversation_id"]

    # Follow-up question using the same conversation
    second_result = analyze_dataset_question(
        dataset_id=DATASET_ID,
        user_id=USER_ID,
        user_question="Which product contributed the most to that revenue?",
        conversation_id=conversation_id
    )

    assert second_result["success"] is True

    # Verify both questions use the same conversation
    assert second_result["conversation_id"] == conversation_id

    # Verify follow-up SQL was generated
    assert isinstance(second_result["sql"], str)
    assert second_result["sql"].strip()

    # Verify follow-up answer
    assert isinstance(second_result["answer"], str)
    assert second_result["answer"].strip()

    print("\n========== FOLLOW-UP TEST ==========")
    print("Conversation ID:", conversation_id)

    print("\nFirst Question:")
    print("What is the total revenue?")

    print("\nFirst Answer:")
    print(first_result["answer"])

    print("\nFollow-up Question:")
    print("Which product contributed the most to that revenue?")

    print("\nFollow-up SQL:")
    print(second_result["sql"])

    print("\nFollow-up Answer:")
    print(second_result["answer"])

    print("\n====================================")
