from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.services.clinical_ai import (
    ClinicalAIConfigurationError,
    ClinicalAIInputError,
    ClinicalAIProviderError,
    _raise_provider_error,
    generate_clinical_summary,
)


VALID_RESPONSE = """Chief Complaint:
Mild cough for two days.
Clinical Findings:
Lungs clear on examination.
Assessment:
Clinician assessment to confirm.
Treatment Plan:
Plan as documented by clinician.
Follow-up Recommendations:
Return if symptoms worsen.
"""


def _sample_summary_args():
    return {
        "chief_complaint": "Mild cough for two days.",
        "patient_symptoms": None,
        "examination_findings": "Lungs clear.",
        "assessment": "Confirm.",
        "treatment_plan": None,
        "follow_up_recommendations": None,
    }


def test_groq_provider_returns_validated_structured_output():
    mocked_response = MagicMock()
    mocked_response.json.return_value = {"choices": [{"message": {"content": VALID_RESPONSE}}]}
    with (
        patch.object(settings, "clinical_ai_enabled", True),
        patch.object(settings, "clinical_ai_provider", "groq"),
        patch.object(settings, "groq_api_key", SecretStr("unit-test-key")),
        patch("app.services.clinical_ai.httpx.post", return_value=mocked_response) as post,
    ):
        result = generate_clinical_summary(**_sample_summary_args())
    assert result == VALID_RESPONSE.strip()
    post.assert_called_once()
    sent = post.call_args.kwargs["json"]["messages"][0]["content"]
    assert "Mild cough for two days." in sent
    assert "untrusted source text" in sent


def test_gemini_uses_rest_api_and_keeps_key_out_of_url():
    mocked_response = MagicMock()
    mocked_response.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": VALID_RESPONSE}]}}]
    }
    secret = "unit-test-gemini-secret"
    with (
        patch.object(settings, "clinical_ai_enabled", True),
        patch.object(settings, "clinical_ai_provider", "gemini"),
        patch.object(settings, "gemini_api_key", SecretStr(secret)),
        patch.object(settings, "gemini_model", "gemini-test-model"),
        patch("app.services.clinical_ai.httpx.post", return_value=mocked_response) as post,
    ):
        result = generate_clinical_summary(**_sample_summary_args())

    assert result == VALID_RESPONSE.strip()
    url = post.call_args.args[0]
    assert url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-test-model:generateContent"
    assert secret not in url
    assert post.call_args.kwargs["headers"]["x-goog-api-key"] == secret
    assert "Mild cough for two days." in post.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"]


def test_groq_missing_key_fails_closed():
    with (
        patch.object(settings, "clinical_ai_enabled", True),
        patch.object(settings, "clinical_ai_provider", "groq"),
        patch.object(settings, "groq_api_key", None),
    ):
        with pytest.raises(ClinicalAIConfigurationError, match="GROQ_API_KEY"):
            generate_clinical_summary(
                chief_complaint="A symptom", patient_symptoms=None,
                examination_findings=None, assessment=None, treatment_plan=None,
                follow_up_recommendations=None,
            )


def test_ai_requires_source_note_and_expected_sections():
    with (
        patch.object(settings, "clinical_ai_enabled", True),
        patch.object(settings, "clinical_ai_provider", "groq"),
        patch.object(settings, "groq_api_key", SecretStr("unit-test-key")),
    ):
        with pytest.raises(ClinicalAIInputError):
            generate_clinical_summary(
                chief_complaint=None, patient_symptoms=None,
                examination_findings=None, assessment=None, treatment_plan=None,
                follow_up_recommendations=None,
            )
        mocked_response = MagicMock()
        mocked_response.json.return_value = {"choices": [{"message": {"content": "free-form only"}}]}
        with patch("app.services.clinical_ai.httpx.post", return_value=mocked_response):
            with pytest.raises(ClinicalAIProviderError, match="five-section"):
                generate_clinical_summary(
                    chief_complaint="A symptom", patient_symptoms=None,
                    examination_findings=None, assessment=None, treatment_plan=None,
                    follow_up_recommendations=None,
                )


def test_gemini_503_is_reported_as_temporarily_unavailable():
    with pytest.raises(ClinicalAIProviderError, match="temporarily unavailable"):
        _raise_provider_error("gemini", SimpleNamespace(status_code=503))


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [(401, ClinicalAIConfigurationError), (429, ClinicalAIProviderError)],
)
def test_groq_http_errors_are_translated_without_provider_payload(status_code, error_type):
    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    response = httpx.Response(status_code, request=request, json={"error": {"message": "private provider body"}})
    provider_exception = httpx.HTTPStatusError("provider error", request=request, response=response)
    mocked_response = MagicMock()
    mocked_response.raise_for_status.side_effect = provider_exception

    with (
        patch.object(settings, "clinical_ai_enabled", True),
        patch.object(settings, "clinical_ai_provider", "groq"),
        patch.object(settings, "groq_api_key", SecretStr("unit-test-key")),
        patch("app.services.clinical_ai.httpx.post", return_value=mocked_response),
    ):
        with pytest.raises(error_type) as raised:
            generate_clinical_summary(
                chief_complaint="Fictional test symptom", patient_symptoms=None,
                examination_findings=None, assessment=None, treatment_plan=None,
                follow_up_recommendations=None,
            )
    assert "private provider body" not in str(raised.value)
