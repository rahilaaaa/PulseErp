from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import HasProjectManagementPermission
from .serializers import TaskReadSerializer
from .services import workspace, workspace_history as history
from .services.collaboration import _display_name
from .submission_serializers import TaskCommentReadSerializer, TaskSubmissionReadSerializer
from .workspace_serializers import HistoryParams, WorkspaceEditSerializer


def context(request, task_id):
    return dict(company=request.company, actor=request.user,
                membership=request.company_membership, task_id=task_id)


def summary(scope):
    task = dict(TaskReadSerializer(scope.task).data, submission_policy_snapshot=scope.policy)
    return Response(dict(task=task, **scope.summary(), **history.previews(scope)))


class WorkspaceView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.tasks.view_all", "project_management.tasks.view_project",
                "project_management.tasks.view_own"],
        "PATCH": ["project_management.tasks.update", "project_management.tasks.assign",
                  "project_management.tasks.reassign"],
    }

    def get(self, request, task_id):
        return summary(workspace.Workspace(**context(request, task_id)))

    def patch(self, request, task_id):
        serializer = WorkspaceEditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        scope = workspace.edit(**context(request, task_id), data=dict(serializer.validated_data))
        return summary(scope) if scope else Response(status=204)


class WorkspaceHistoryView(WorkspaceView):
    http_method_names = ["get", "head", "options"]
    section = ""
    filters = {
        "people": {"field", "search", "subject", "after"},
        "submissions": {"page", "status", "version"},
        "reviews": {"page", "decision", "version"},
        "comments": {"cursor", "files"},
        "activity": {"cursor", "event", "version"},
    }

    def get(self, request, task_id, source=None, pk=None):
        scope = workspace.Workspace(**context(request, task_id))
        if pk is not None:
            if pk > 9223372036854775807:
                raise NotFound()
            if source:
                return Response(history.activity(scope, {}, source, pk, context={"request": request}))
            row = scope.detail(pk)
            payload = TaskSubmissionReadSerializer(row, context={"request": request}).data
            return Response(dict(payload, submitter=_display_name(row.submitter),
                                 reviewer=_display_name(row.review.reviewer if hasattr(row, "review") else row.reviewer),
                                 can_decide=scope.pending() == row.pk))
        allowed = self.filters[self.section]
        if self.section != "people":
            allowed = allowed | {"person", "start", "end", "search", "oldest"}
        if set(request.query_params) - allowed:
            raise ValidationError("Unsupported history filter.")
        # A QueryDict makes DRF treat omitted booleans as False, so validate a plain dict.
        serializer = HistoryParams(data=request.query_params.dict())
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data
        if self.section == "people":
            return Response(history.people(scope, params))
        if self.section == "activity":
            return Response(history.activity(scope, params))
        if self.section == "comments":
            page = history.comments(scope, params)
            page["results"] = TaskCommentReadSerializer(
                page["results"], many=True, context={"request": request},
            ).data
            return Response(page)
        return Response(history.versions(scope, params, self.section == "reviews"))
