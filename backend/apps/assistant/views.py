from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import limits
from .context import build_ctx, read, sign
from .orchestrator import suggestions, take_turn
from .provider import ProviderError

MAX_QUESTION = 500


class ProviderUnavailable(APIException):
    status_code = 503
    default_detail = "I can’t understand free-text questions right now. Suggested questions still work."
    default_code = "provider_error"


class AssistantView(APIView):
    permission_classes = [IsAuthenticated]

    def finalize_response(self, *args, **kwargs):
        response = super().finalize_response(*args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class Capabilities(AssistantView):
    def get(self, request):
        ctx = build_ctx(request)
        if not limits.enabled(ctx):
            return Response({"enabled": False})
        return Response({
            "enabled": True, "timezone": ctx.company.timezone, "suggestions": suggestions(ctx),
            "context": sign(ctx, "context", {"last": None, "refs": []}),
        })


class Messages(AssistantView):
    def post(self, request):
        ctx = build_ctx(request)
        if not limits.enabled(ctx):
            raise PermissionDenied()
        text, choice = request.data.get("text"), request.data.get("choice")
        if (text is None) == (choice is None):
            raise ValidationError("Send either a question or an option.")
        if text is not None and (not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_QUESTION):
            raise ValidationError(f"Enter a question of up to {MAX_QUESTION} characters.")
        state = read(ctx, "context", request.data.get("context"))
        with limits.recorded(ctx) as run:
            try:
                return Response(take_turn(request, ctx, state=state, text=text, choice=choice, run=run))
            except ProviderError as exc:
                raise ProviderUnavailable() from exc
