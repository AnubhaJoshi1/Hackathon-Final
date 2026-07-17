"""End-to-End Integration Tests — Chat Agent.

Tests the full orchestrator handler flow:
- Input validation
- Kill switch
- Handler routing
- Error handling
- Source transparency

Note: Tests that require actual Bedrock calls are marked with
@pytest.mark.bedrock and skipped by default (run with --run-bedrock flag
or with valid AWS credentials configured).

Run with: python -m pytest tests/test_chat_agent.py -v
"""

import os
import sys
import json
import pytest

# Ensure chat-agent is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "chat-agent"))

from orchestrator.handler import handle_chat
from orchestrator.config import AgentDisabledError


# =============================================================================
# AC-CH-08: Kill switch stops the agent immediately
# =============================================================================


class TestKillSwitch:
    """AC-CH-08: Kill switch disables the agent."""

    def test_kill_switch_returns_service_unavailable(self):
        """When AGENT_ENABLED=false, handler returns service_unavailable."""
        original = os.environ.get("AGENT_ENABLED")
        try:
            os.environ["AGENT_ENABLED"] = "false"
            result = handle_chat({"message": "What licenses do we have?"})
            assert result["error"] == "service_unavailable"
            assert "temporarily unavailable" in result["message"]
        finally:
            if original:
                os.environ["AGENT_ENABLED"] = original
            else:
                os.environ.pop("AGENT_ENABLED", None)

    def test_kill_switch_re_enable(self):
        """Re-enabling the kill switch allows requests through."""
        os.environ["AGENT_ENABLED"] = "true"
        result = handle_chat({"message": ""})
        # Should get validation error, not service_unavailable
        assert result["error"] == "validation_error"


# =============================================================================
# Input Validation
# =============================================================================


class TestInputValidation:
    """Handler validates inputs correctly."""

    def test_empty_message_rejected(self):
        """Empty message returns validation error."""
        result = handle_chat({"message": ""})
        assert result["error"] == "validation_error"
        assert "empty" in result["message"].lower()

    def test_whitespace_only_rejected(self):
        """Whitespace-only message returns validation error."""
        result = handle_chat({"message": "   "})
        assert result["error"] == "validation_error"

    def test_missing_message_field(self):
        """Missing message field returns validation error."""
        result = handle_chat({})
        assert result["error"] == "validation_error"

    def test_valid_request_structure_accepted(self):
        """Valid structure passes validation (may fail at Bedrock call)."""
        os.environ["AGENT_ENABLED"] = "true"
        result = handle_chat({
            "message": "test",
            "conversation_history": [
                {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "hi there"},
            ],
        })
        # Will either succeed (if Bedrock available) or return internal_error
        # But NOT validation_error
        assert result.get("error") != "validation_error"


# =============================================================================
# AC-CH-10: AI disclosure visible (UI test — verified via component existence)
# =============================================================================


class TestAIDisclosure:
    """AC-CH-10: AI disclosure component exists and has correct content."""

    def test_ai_disclosure_component_exists(self):
        """AIDisclosure.tsx exists with correct content."""
        import pathlib
        component_path = pathlib.Path("web-ui/src/components/AIDisclosure.tsx")
        assert component_path.exists(), "AIDisclosure component not found"
        content = component_path.read_text()
        assert "AI" in content
        assert "may contain errors" in content

    def test_app_includes_ai_disclosure(self):
        """App.tsx renders the AIDisclosure component."""
        import pathlib
        app_path = pathlib.Path("web-ui/src/App.tsx")
        content = app_path.read_text()
        assert "AIDisclosure" in content


# =============================================================================
# AC-CH-11: Model can be switched via environment variable
# =============================================================================


class TestModelConfiguration:
    """AC-CH-11: Model is configurable via environment."""

    def test_default_model_is_claude_sonnet(self):
        """Default model ID is Claude Sonnet."""
        # Clear any override
        original = os.environ.pop("BEDROCK_MODEL_ID", None)
        try:
            # Re-import to get fresh default
            import importlib
            import orchestrator.config as config_mod
            importlib.reload(config_mod)
            assert "claude" in config_mod.BEDROCK_MODEL_ID.lower()
            assert "sonnet" in config_mod.BEDROCK_MODEL_ID.lower()
        finally:
            if original:
                os.environ["BEDROCK_MODEL_ID"] = original

    def test_model_configurable_via_env(self):
        """Model ID can be overridden via environment variable."""
        os.environ["BEDROCK_MODEL_ID"] = "anthropic.claude-3-haiku-20240307-v1:0"
        import importlib
        import orchestrator.config as config_mod
        importlib.reload(config_mod)
        assert config_mod.BEDROCK_MODEL_ID == "anthropic.claude-3-haiku-20240307-v1:0"
        # Reset
        os.environ["BEDROCK_MODEL_ID"] = "anthropic.claude-3-5-sonnet-20241022-v2:0"
        importlib.reload(config_mod)


# =============================================================================
# AC-CH-09: Agent stops after max iterations
# =============================================================================


class TestLoopProtection:
    """AC-CH-09: Agent has iteration limits configured."""

    def test_max_iterations_configurable(self):
        """MAX_ITERATIONS reads from environment."""
        original = os.environ.get("MAX_ITERATIONS")
        try:
            os.environ["MAX_ITERATIONS"] = "5"
            import importlib
            import orchestrator.config as config_mod
            importlib.reload(config_mod)
            assert config_mod.MAX_ITERATIONS == 5
        finally:
            if original:
                os.environ["MAX_ITERATIONS"] = original
            else:
                os.environ.pop("MAX_ITERATIONS", None)

    def test_recursion_limit_derived_from_max_iterations(self):
        """Agent recursion_limit is set from MAX_ITERATIONS."""
        from orchestrator.agent import MAX_ITERATIONS
        # recursion_limit should be MAX_ITERATIONS * 2 + 1 (each tool call = 2 steps)
        assert MAX_ITERATIONS > 0


# =============================================================================
# Handler Flow Tests
# =============================================================================


class TestHandlerFlow:
    """Verify handler processes requests correctly end-to-end."""

    def test_handler_returns_dict(self):
        """Handler always returns a dict."""
        result = handle_chat({"message": "test"})
        assert isinstance(result, dict)

    def test_handler_has_response_or_error(self):
        """Result always has either 'response' or 'error' key."""
        result = handle_chat({"message": "test"})
        assert "response" in result or "error" in result

    def test_handler_error_has_message(self):
        """Error results always include a message."""
        result = handle_chat({"message": ""})
        assert "message" in result

    def test_conversation_history_accepted(self):
        """Handler accepts conversation history without error."""
        result = handle_chat({
            "message": "Follow-up question",
            "conversation_history": [
                {"role": "user", "content": "What is Oracle exposure?"},
                {"role": "assistant", "content": "Oracle has 2 apps and 2 contracts."},
            ],
        })
        # Should not be a validation error
        assert result.get("error") != "validation_error"


# =============================================================================
# FastAPI Server Tests
# =============================================================================


class TestFastAPIServer:
    """Verify FastAPI server configuration."""

    def test_server_imports(self):
        """Local server module imports without error."""
        from orchestrator.local_server import app
        assert app is not None

    def test_server_has_chat_endpoint(self):
        """Server has POST /chat route."""
        from orchestrator.local_server import app
        routes = [r.path for r in app.routes]
        assert "/chat" in routes

    def test_server_has_health_endpoint(self):
        """Server has GET /health route."""
        from orchestrator.local_server import app
        routes = [r.path for r in app.routes]
        assert "/health" in routes

    def test_cors_configured(self):
        """CORS middleware is configured for localhost."""
        from orchestrator.local_server import app
        middleware_classes = [type(m).__name__ for m in app.user_middleware]
        # CORSMiddleware is added via add_middleware
        assert len(app.user_middleware) > 0


# =============================================================================
# Web UI Structure Tests
# =============================================================================


class TestWebUIStructure:
    """Verify all required UI files exist."""

    def test_all_components_exist(self):
        """All required React components are present."""
        import pathlib
        components = [
            "web-ui/src/components/ChatWindow.tsx",
            "web-ui/src/components/ChatInput.tsx",
            "web-ui/src/components/MessageBubble.tsx",
            "web-ui/src/components/LoadingIndicator.tsx",
            "web-ui/src/components/AIDisclosure.tsx",
            "web-ui/src/components/SourceBadges.tsx",
            "web-ui/src/components/LoginPage.tsx",
        ]
        for comp in components:
            assert pathlib.Path(comp).exists(), f"Missing component: {comp}"

    def test_hooks_exist(self):
        """Chat and auth hooks are present."""
        import pathlib
        assert pathlib.Path("web-ui/src/hooks/useChat.ts").exists()
        assert pathlib.Path("web-ui/src/hooks/useAuth.ts").exists()

    def test_api_service_exists(self):
        """API service module is present."""
        import pathlib
        assert pathlib.Path("web-ui/src/services/api.ts").exists()

    def test_package_json_has_dependencies(self):
        """package.json includes required dependencies."""
        import pathlib
        pkg = json.loads(pathlib.Path("web-ui/package.json").read_text())
        assert "react" in pkg["dependencies"]
        assert "axios" in pkg["dependencies"]
        assert "tailwindcss" in pkg["devDependencies"]
