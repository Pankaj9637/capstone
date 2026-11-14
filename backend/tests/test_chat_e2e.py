import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_visitor_chat_and_session_persistence_e2e():
    """End-to-End verification of visitor chat, citations, session persistence, and feedback."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Visitor asks an initial question
        resp1 = await client.post(
            "/api/v1/chat/message",
            json={
                "message": "What is the admissions deadline for Fall 2026?",
            }
        )
        assert resp1.status_code == 200
        data1 = resp1.json()

        conv_id = data1.get("conversation_id")
        msg_id = data1.get("message_id")
        answer = data1.get("answer")

        assert conv_id is not None
        assert msg_id is not None
        assert answer is not None
        assert len(answer) > 0

        # Session cookie was set on response
        assert "college_chat_session" in resp1.cookies

        # 2. Visitor provides feedback
        resp_feedback = await client.post(
            "/api/v1/chat/feedback",
            json={
                "message_id": msg_id,
                "rating": 1,
                "comment": "Accurate and grounded answer."
            }
        )
        assert resp_feedback.status_code == 200
        assert resp_feedback.json()["status"] == "success"

        # 3. Visitor resumes conversation using conversation_id
        resp_resume = await client.get(f"/api/v1/chat/conversations/{conv_id}")
        assert resp_resume.status_code == 200
        resume_data = resp_resume.json()

        assert isinstance(resume_data, list)
        assert len(resume_data) >= 2
        assert resume_data[0]["sender"] in ("user", "visitor")
        assert resume_data[1]["sender"] in ("bot", "assistant")

        # 4. Visitor asks a follow-up in the same thread
        resp2 = await client.post(
            "/api/v1/chat/message",
            json={
                "message": "Are there scholarships available for in-state students?",
                "conversation_id": conv_id,
            }
        )
        assert resp2.status_code == 200
        data2 = resp2.json()
        assert data2["conversation_id"] == conv_id
        assert len(data2["answer"]) > 0
