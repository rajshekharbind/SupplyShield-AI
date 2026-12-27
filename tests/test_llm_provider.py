from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from agents.llm_provider import NarrativeLLMProvider


def test_ollama_success_returns_generated_text():
    facts = {"shipment_code": "TEST-001"}
    provider = NarrativeLLMProvider(provider="ollama")

    with patch("agents.llm_provider.urllib.request.urlopen") as mock_urlopen:
        response = mock_urlopen.return_value.__enter__.return_value
        response.read.return_value = b'{"response": "Shipment requires immediate attention."}'

        text, provider_used = provider.summarize(facts)

    mock_urlopen.assert_called_once()
    assert text == "Shipment requires immediate attention."
    assert provider_used == f"ollama:{provider.ollama_model}"


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(
            TimeoutError("Request timed out"),
            id="timeout",
        ),
        pytest.param(
            HTTPError(
                url="http://localhost:11434/api/generate",
                code=500,
                msg="Internal Server Error",
                hdrs=None,
                fp=None,
            ),
            id="http-500",
        ),
    ],
)
def test_ollama_error_falls_back_to_mock(error):
    facts = {"shipment_code": "TEST-001"}
    provider = NarrativeLLMProvider(provider="ollama")
    expected = NarrativeLLMProvider(provider="mock").summarize(facts)

    with patch(
        "agents.llm_provider.urllib.request.urlopen",
        side_effect=error,
    ) as mock_urlopen:
        result = provider.summarize(facts)

    mock_urlopen.assert_called_once()
    assert result == expected


@pytest.mark.parametrize(
    "response_body",
    [
        pytest.param(b'{"response": ""}', id="empty-response"),
        pytest.param(b'{"response": ', id="malformed-json"),
    ],
)
def test_ollama_invalid_response_falls_back_to_mock(response_body):
    facts = {"shipment_code": "TEST-001"}
    provider = NarrativeLLMProvider(provider="ollama")
    expected = NarrativeLLMProvider(provider="mock").summarize(facts)

    with patch("agents.llm_provider.urllib.request.urlopen") as mock_urlopen:
        response = mock_urlopen.return_value.__enter__.return_value
        response.read.return_value = response_body

        result = provider.summarize(facts)

    mock_urlopen.assert_called_once()
    response.read.assert_called_once()
    assert result == expected
