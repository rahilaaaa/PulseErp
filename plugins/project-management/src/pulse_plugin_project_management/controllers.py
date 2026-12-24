import uuid

from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils import timezone

from . import repositories
from .models import Project, Task
from .permissions import HasProjectManagementPermission
from .serializers import (
    ProjectMemberReadSerializer,
    ProjectMemberWriteSerializer,
    ProjectReadSerializer,
    ProjectWriteSerializer,
    TaskReadSerializer,
    TaskWriteSerializer,
    TaskReassignSerializer,
    TaskStatusSerializer,
)
from .services import monitoring
from .services import projects as project_service
from .services import tasks as task_service
from .services import policies as policy_service
from .services import submissions as submission_service
from .submission_serializers import (
    ReviewDecisionSerializer,
    ReviewerAssignmentSerializer,
    SubmissionAttachmentWriteSerializer,
    SubmissionDraftWriteSerializer,
    SubmissionLinkWriteSerializer,
    SubmissionPolicyReadSerializer,
    SubmissionPolicyWriteSerializer,
    TaskCommentReadSerializer,
    TaskCommentWriteSerializer,
    TaskPolicyAssignmentSerializer,
    TaskReviewQueueSerializer,
    TaskSubmissionReadSerializer,
)
from .services import collaboration as collaboration_service
from .services import reviews as review_service
from .models import TaskSubmissionPolicy
from django.http import FileResponse
from django.utils.text import get_valid_filename
from apps.company_modules.permissions import HasInstalledModule
from apps.memberships.permissions.company_access import HasActiveCompany


class ProjectPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


class ProjectManagementHomeView(APIView):
    module_key = "project_management"
    permission_classes = [IsAuthenticated, HasActiveCompany, HasInstalledModule]

    def get(self, request):
        return Response({
            "module": "Project Management",
            "status": "available",
            "company": {"id": request.company.id, "name": request.company.name},
        })


class ProjectListCreateView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.projects.view_own", "project_management.projects.view_all"],
        "POST": ["project_management.projects.create"],
    }

    def get(self, request):
        projects = project_service.list_projects(
            company=request.company,
            membership=request.company_membership,
            actor=request.user,
            search=request.query_params.get("search", ""),
            status=request.query_params.get("status", ""),
            project_type=request.query_params.get("type", ""),
            mine_only=request.query_params.get("mine", "").lower() == "true",
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(projects, request, view=self)
        return paginator.get_paginated_response(ProjectReadSerializer(page, many=True).data)

    def post(self, request):
        serializer = ProjectWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = project_service.create_project(
            company=request.company, actor=request.user,
            membership=request.company_membership,
            validated_data=serializer.validated_data,
        )
        project = repositories.project_for_company(company=request.company, project_id=project.pk)
        return Response(ProjectReadSerializer(project).data, status=status.HTTP_201_CREATED)


class ProjectDetailView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.projects.view_own", "project_management.projects.view_all"],
        "PATCH": ["project_management.projects.update", "project_management.projects.manage_assigned"],
    }

    def get(self, request, project_id):
        project = project_service.get_project(
            company=request.company, membership=request.company_membership,
            actor=request.user, project_id=project_id,
        )
        return Response(ProjectReadSerializer(project).data)

    def patch(self, request, project_id):
        serializer = ProjectWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        project = project_service.update_project(
            company=request.company, actor=request.user,
            membership=request.company_membership, project_id=project_id,
            validated_data=serializer.validated_data,
        )
        project = repositories.project_for_company(company=request.company, project_id=project.pk)
        return Response(ProjectReadSerializer(project).data)


class ProjectMembersView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.members.view"],
        "POST": ["project_management.members.manage"],
    }

    def get(self, request, project_id):
        members = project_service.list_project_members(
            company=request.company, actor=request.user,
            membership=request.company_membership, project_id=project_id,
        )
        return Response(ProjectMemberReadSerializer(members, many=True).data)

    def post(self, request, project_id):
        serializer = ProjectMemberWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = project_service.add_project_member(
            company=request.company, actor=request.user,
            membership=request.company_membership, project_id=project_id,
            membership_id=serializer.validated_data["membership_id"],
        )
        return Response(ProjectMemberReadSerializer(member).data, status=status.HTTP_201_CREATED)


class ProjectMemberDetailView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"DELETE": ["project_management.members.manage"]}

    def delete(self, request, project_id, membership_id):
        project_service.remove_project_member(
            company=request.company, actor=request.user,
            membership=request.company_membership, project_id=project_id,
            membership_id=membership_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class EligibleProjectMembersView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": [
            "project_management.members.manage",
            "project_management.projects.create",
            "project_management.projects.update",
            "project_management.projects.manage_assigned",
        ],
    }

    def get(self, request):
        members = project_service.list_eligible_members(
            company=request.company, actor=request.user,
            membership=request.company_membership,
            project_id=request.query_params.get("project_id"),
        )
        return Response([{
            "id": row.pk,
            "name": row.user.get_full_name().strip() or row.user.email,
            "email": row.user.email,
        } for row in members])


class ProjectOverviewView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": [
            "project_management.overview.view",
            "project_management.projects.view_own",
            "project_management.projects.view_all",
        ],
    }

    def get(self, request):
        projects = project_service.overview_project_counts(
            company=request.company, membership=request.company_membership,
            actor=request.user,
        )
        counts = {status_value: 0 for status_value, _label in Project.Status.choices}
        for row in repositories.project_status_counts(projects):
            counts[row["status"]] = row["total"]
        body = {"total": sum(counts.values()), "by_status": counts}
        scope = monitoring.build_scope(
            company=request.company, membership=request.company_membership, actor=request.user,
        )
        if monitoring.OVERVIEW_PERMISSION in scope.permissions:
            body.update(monitoring.overview(scope))
        return Response(body)


class TaskListCreateView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all"],
        "POST": ["project_management.tasks.create"],
    }

    def get(self, request):
        tasks, summary = task_service.list_tasks(
            company=request.company, membership=request.company_membership, actor=request.user,
            search=request.query_params.get("search", ""), status=request.query_params.get("status", ""),
            priority=request.query_params.get("priority", ""), project_id=request.query_params.get("project_id", ""),
            assignee_id=request.query_params.get("assignee_membership_id", ""),
            due_before=request.query_params.get("due_before", ""), due_after=request.query_params.get("due_after", ""),
            mine=request.query_params.get("mine", "").lower() == "true",
            bucket=request.query_params.get("bucket", ""),
            ordering=request.query_params.get("ordering", "due_date"),
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(tasks, request, view=self)
        response = paginator.get_paginated_response(TaskReadSerializer(page, many=True).data)
        response.data["summary"] = summary
        return response

    def post(self, request):
        serializer = TaskWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        project_id = data.pop("project_id", None)
        if not project_id or "assignee_membership_id" not in data:
            return Response({"detail": "Project and assignee are required."}, status=status.HTTP_400_BAD_REQUEST)
        assignee_membership_id = data.pop("assignee_membership_id")
        task = task_service.create_task(
            company=request.company, actor=request.user, membership=request.company_membership,
            project_id=project_id, data={**data, "assignee_membership_id": assignee_membership_id},
        )
        return Response(TaskReadSerializer(task).data, status=status.HTTP_201_CREATED)


class TaskDetailView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all"],
        "PATCH": ["project_management.tasks.update"],
    }

    def get(self, request, task_id):
        task = task_service.get_task(company=request.company, membership=request.company_membership, actor=request.user, task_id=task_id)
        return Response(TaskReadSerializer(task).data)

    def patch(self, request, task_id):
        serializer = TaskWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        forbidden = {"project_id", "assignee_membership_id", "status", "completed_at", "assigned_by", "created_by", "project", "submission_policy_id", "reviewer_membership_id"}.intersection(request.data.keys())
        if forbidden:
            return Response({"detail": "Workflow, project and assignment fields use dedicated operations."}, status=status.HTTP_400_BAD_REQUEST)
        task = task_service.update_task(
            company=request.company, membership=request.company_membership,
            actor=request.user, task_id=task_id, data=data,
        )
        return Response(TaskReadSerializer(task).data)


class TaskStartView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.tasks.update_own_status"]}

    def post(self, request, task_id):
        task = task_service.start_task(company=request.company, membership=request.company_membership, actor=request.user, task_id=task_id)
        return Response(TaskReadSerializer(task).data)


class TaskReassignView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.tasks.assign", "project_management.tasks.reassign"]}

    def post(self, request, task_id):
        serializer = TaskReassignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = task_service.reassign_task(
            company=request.company, membership=request.company_membership,
            actor=request.user, task_id=task_id,
            assignee_membership_id=serializer.validated_data["assignee_membership_id"],
        )
        return Response(TaskReadSerializer(task).data)


class TaskCancelView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.tasks.cancel"]}

    def post(self, request, task_id):
        task = task_service.cancel_task(company=request.company, membership=request.company_membership, actor=request.user, task_id=task_id)
        return Response(TaskReadSerializer(task).data)


class TaskReopenView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.tasks.reopen"]}

    def post(self, request, task_id):
        task = task_service.reopen_task(company=request.company, membership=request.company_membership, actor=request.user, task_id=task_id)
        return Response(TaskReadSerializer(task).data)


class ProjectTasksView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all"],
        "POST": ["project_management.tasks.create"],
    }

    def get(self, request, project_id):
        summary, tasks = task_service.project_task_summary(
            company=request.company, membership=request.company_membership, actor=request.user, project_id=project_id,
        )
        if request.query_params.get("summary_only") == "true":
            return Response(summary)
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(tasks, request, view=self)
        result = paginator.get_paginated_response(TaskReadSerializer(page, many=True).data)
        result.data["scope"] = summary["scope"]
        result.data["summary"] = summary
        return result

    def post(self, request, project_id):
        serializer = TaskWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("project_id", None)
        assignee_id = data.pop("assignee_membership_id", None)
        if not assignee_id:
            return Response({"assignee_membership_id": "An assignee is required."}, status=status.HTTP_400_BAD_REQUEST)
        task = task_service.create_task(
            company=request.company, actor=request.user, membership=request.company_membership,
            project_id=project_id, data={**data, "assignee_membership_id": assignee_id},
        )
        return Response(TaskReadSerializer(task).data, status=status.HTTP_201_CREATED)


class ProjectStatusView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.projects.change_status"]}

    def post(self, request, project_id):
        serializer = TaskStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = task_service.change_project_status(
            company=request.company, membership=request.company_membership, actor=request.user,
            project_id=project_id, new_status=serializer.validated_data["status"],
        )
        return Response(ProjectReadSerializer(project).data)


class SubmissionPolicyListCreateView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.policies.view"],
        "POST": ["project_management.policies.create"],
    }

    def get(self, request):
        policies = policy_service.policy_visible(actor=request.user, company=request.company)
        search = request.query_params.get("search", "").strip()
        active = request.query_params.get("active")
        if search:
            policies = policies.filter(name__icontains=search)
        if active in ("true", "false"):
            policies = policies.filter(is_active=active == "true")
        return Response(SubmissionPolicyReadSerializer(policies, many=True).data)

    def post(self, request):
        serializer = SubmissionPolicyWriteSerializer(data=request.data, context={"company": request.company})
        serializer.is_valid(raise_exception=True)
        policy = policy_service.create_policy(
            company=request.company, actor=request.user,
            membership=request.company_membership, data=serializer.validated_data,
        )
        return Response(SubmissionPolicyReadSerializer(policy).data, status=status.HTTP_201_CREATED)


class SubmissionPolicyDetailView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.policies.view"],
        "PATCH": ["project_management.policies.update"],
    }

    def get(self, request, policy_id):
        policy = repositories.policy_for_company(company=request.company, policy_id=policy_id)
        if policy is None:
            from rest_framework.exceptions import NotFound

            raise NotFound("Submission policy not found.")
        return Response(SubmissionPolicyReadSerializer(policy).data)

    def patch(self, request, policy_id):
        policy = repositories.policy_for_company(company=request.company, policy_id=policy_id)
        if policy is None:
            from rest_framework.exceptions import NotFound

            raise NotFound("Submission policy not found.")
        serializer = SubmissionPolicyWriteSerializer(
            policy, data=request.data, partial=True, context={"company": request.company},
        )
        serializer.is_valid(raise_exception=True)
        policy = policy_service.update_policy(
            company=request.company, actor=request.user,
            membership=request.company_membership, policy_id=policy_id,
            data=serializer.validated_data,
        )
        return Response(SubmissionPolicyReadSerializer(policy).data)


class SubmissionPolicyDeactivateView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.policies.deactivate"]}

    def post(self, request, policy_id):
        policy = policy_service.deactivate_policy(
            company=request.company, actor=request.user,
            membership=request.company_membership, policy_id=policy_id,
        )
        return Response(SubmissionPolicyReadSerializer(policy).data)


class CompanyDefaultPolicyView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.policies.assign"]}

    def post(self, request):
        serializer = TaskPolicyAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        policy = policy_service.set_company_default(
            company=request.company, actor=request.user,
            membership=request.company_membership,
            policy_id=serializer.validated_data.get("policy_id"),
        )
        return Response(SubmissionPolicyReadSerializer(policy).data if policy else {"policy_id": None})


class ProjectSubmissionPolicyView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.policies.assign"]}

    def post(self, request, project_id):
        serializer = TaskPolicyAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = project_service.get_project(
            company=request.company, membership=request.company_membership,
            actor=request.user, project_id=project_id,
        )
        project = policy_service.assign_project_policy(
            company=request.company, actor=request.user,
            membership=request.company_membership, project=project,
            policy_id=serializer.validated_data.get("policy_id"),
        )
        project = repositories.project_for_company(company=request.company, project_id=project.pk)
        return Response(ProjectReadSerializer(project).data)


class TaskSubmissionPolicyView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.policies.assign"]}

    def post(self, request, task_id):
        serializer = TaskPolicyAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = task_service.get_task(
            company=request.company, membership=request.company_membership,
            actor=request.user, task_id=task_id,
        )
        task = policy_service.assign_task_policy(
            company=request.company, actor=request.user, membership=request.company_membership,
            task=task, policy_id=serializer.validated_data.get("policy_id"),
            reviewer_membership_id=serializer.validated_data.get("reviewer_membership_id"),
        )
        return Response(TaskReadSerializer(task).data)


class TaskSubmissionsView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.submissions.view_own", "project_management.submissions.view_project", "project_management.submissions.view_all"],
        "POST": ["project_management.submissions.create", "project_management.submissions.submit_on_behalf"],
    }

    def get(self, request, task_id):
        submissions = submission_service.list_submissions(
            company=request.company, actor=request.user,
            membership=request.company_membership, task_id=task_id,
        )
        return Response(TaskSubmissionReadSerializer(submissions, many=True, context={"request": request}).data)

    def post(self, request, task_id):
        submission, created = submission_service.create_or_get_draft(
            company=request.company, actor=request.user,
            membership=request.company_membership, task_id=task_id,
        )
        return Response(
            TaskSubmissionReadSerializer(submission, context={"request": request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class SubmissionDetailView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": [
            "project_management.submissions.view_own", "project_management.submissions.view_project",
            "project_management.submissions.view_all", "project_management.submissions.review",
        ],
        "PATCH": ["project_management.submissions.create", "project_management.submissions.submit_on_behalf"],
    }

    def get(self, request, submission_id):
        submission = submission_service.get_submission(
            company=request.company, actor=request.user,
            membership=request.company_membership, submission_id=submission_id,
        )
        return Response(TaskSubmissionReadSerializer(submission, context={"request": request}).data)

    def patch(self, request, submission_id):
        serializer = SubmissionDraftWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        submission = submission_service.update_draft(
            company=request.company, actor=request.user,
            membership=request.company_membership, submission_id=submission_id,
            description=serializer.validated_data.get("description", ""),
        )
        return Response(TaskSubmissionReadSerializer(submission, context={"request": request}).data)


class SubmissionSubmitView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.submissions.create", "project_management.submissions.submit_on_behalf"]}

    def post(self, request, submission_id):
        submission = submission_service.submit_draft(
            company=request.company, actor=request.user,
            membership=request.company_membership, submission_id=submission_id,
        )
        return Response(TaskSubmissionReadSerializer(submission, context={"request": request}).data)


class SubmissionAttachmentView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.attachments.upload"]}

    def post(self, request, submission_id):
        serializer = SubmissionAttachmentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attachment = submission_service.add_attachment(
            company=request.company, actor=request.user,
            membership=request.company_membership, submission_id=submission_id,
            evidence_type=serializer.validated_data["evidence_type"],
            upload=serializer.validated_data["file"],
        )
        submission = repositories.submission_for_attachment(company=request.company, attachment_id=attachment.pk)
        return Response(TaskSubmissionReadSerializer(submission, context={"request": request}).data, status=status.HTTP_201_CREATED)


class AttachmentRemoveView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"DELETE": ["project_management.attachments.remove_draft"]}

    def delete(self, request, attachment_id):
        submission_service.remove_attachment(
            company=request.company, actor=request.user,
            membership=request.company_membership, attachment_id=attachment_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AttachmentDownloadView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.attachments.download"]}

    def get(self, request, attachment_id):
        attachment = submission_service.download_attachment(
            company=request.company, actor=request.user,
            membership=request.company_membership, attachment_id=attachment_id,
        )
        try:
            stream = attachment.file.open("rb")
        except FileNotFoundError:
            return Response({"detail": "Evidence file is unavailable."}, status=status.HTTP_404_NOT_FOUND)
        response = FileResponse(stream, as_attachment=True, filename=get_valid_filename(attachment.original_filename))
        response["Content-Type"] = attachment.validated_content_type
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        response["Content-Disposition"] = f'attachment; filename="{get_valid_filename(attachment.original_filename)}"'
        return response


class SubmissionLinkView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.submissions.create"]}

    def post(self, request, submission_id):
        serializer = SubmissionLinkWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link = submission_service.add_link(
            company=request.company, actor=request.user,
            membership=request.company_membership, submission_id=submission_id,
            url=serializer.validated_data["url"],
        )
        return Response({"id": link.pk, "url": link.url, "created_at": link.created_at}, status=status.HTTP_201_CREATED)


class SubmissionLinkRemoveView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"DELETE": ["project_management.submissions.create"]}

    def delete(self, request, link_id):
        submission_service.remove_link(
            company=request.company, actor=request.user,
            membership=request.company_membership, link_id=link_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskReviewQueueView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": [
            "project_management.submissions.review",
            "project_management.submissions.view_project",
            "project_management.submissions.view_all",
        ],
    }

    def get(self, request):
        project_id = request.query_params.get("project_id", "").strip()
        if project_id:
            try:
                uuid.UUID(project_id)
            except ValueError:
                return Response({"project_id": "Choose a valid project."}, status=status.HTTP_400_BAD_REQUEST)
        queryset = review_service.list_pending_reviews(
            company=request.company, actor=request.user, membership=request.company_membership,
            search=request.query_params.get("search", "").strip()[:100], project_id=project_id,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        data = TaskReviewQueueSerializer(page, many=True, context={"request": request}).data
        return paginator.get_paginated_response(data)


class SubmissionReviewView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.submissions.review"]}

    def post(self, request, submission_id):
        serializer = ReviewDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        review_service.decide_submission(
            company=request.company, actor=request.user, membership=request.company_membership,
            submission_id=submission_id, decision=data["decision"], feedback=data["feedback"],
            version=data["version"],
        )
        submission = submission_service.get_submission(
            company=request.company, actor=request.user,
            membership=request.company_membership, submission_id=submission_id,
        )
        return Response(TaskSubmissionReadSerializer(submission, context={"request": request}).data)


class TaskReviewerView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.tasks.assign", "project_management.tasks.reassign"]}

    def post(self, request, task_id):
        serializer = ReviewerAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = review_service.reassign_reviewer(
            company=request.company, actor=request.user, membership=request.company_membership,
            task_id=task_id, reviewer_membership_id=serializer.validated_data["reviewer_membership_id"],
        )
        return Response(TaskReadSerializer(task).data)


class TaskCommentsView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": ["project_management.comments.view"],
        "POST": ["project_management.comments.create"],
    }

    def get(self, request, task_id):
        comments = collaboration_service.list_comments(
            company=request.company, actor=request.user,
            membership=request.company_membership, task_id=task_id,
        )
        return Response(TaskCommentReadSerializer(comments, many=True, context={"request": request}).data)

    def post(self, request, task_id):
        serializer = TaskCommentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = collaboration_service.add_comment(
            company=request.company, actor=request.user, membership=request.company_membership,
            task_id=task_id, body=serializer.validated_data.get("body", ""), uploads=request.FILES.getlist("files"),
        )
        return Response(TaskCommentReadSerializer(comment, context={"request": request}).data, status=status.HTTP_201_CREATED)


class TaskCommentAttachmentDownloadView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.comments.view"]}

    def get(self, request, attachment_id):
        attachment = collaboration_service.get_comment_attachment(
            company=request.company, actor=request.user, membership=request.company_membership,
            attachment_id=attachment_id,
        )
        try:
            stream = attachment.file.open("rb")
        except FileNotFoundError:
            return Response({"detail": "Comment file is unavailable."}, status=status.HTTP_404_NOT_FOUND)
        response = FileResponse(stream, as_attachment=True, filename=get_valid_filename(attachment.original_filename))
        response["Content-Type"] = attachment.validated_content_type
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response


class TaskActivityView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.activity.view"]}

    def get(self, request, task_id):
        entries = collaboration_service.task_activity(
            company=request.company, actor=request.user,
            membership=request.company_membership, task_id=task_id,
        )
        return Response(entries)


class ProjectProgressView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {
        "GET": [
            "project_management.tasks.view_own",
            "project_management.tasks.view_project",
            "project_management.tasks.view_all",
        ],
    }

    def get(self, request, project_id):
        scope = monitoring.build_scope(
            company=request.company, membership=request.company_membership, actor=request.user,
        )
        project = scope.projects.filter(pk=project_id).first()
        if project is None:
            return Response({"detail": "Project not found."}, status=status.HTTP_404_NOT_FOUND)
        progress = monitoring.project_progress(scope, project)
        member_rows = monitoring.project_member_workload(scope, project)
        progress["member_workload"] = member_rows
        progress["member_workload_visible"] = member_rows is not None
        return Response(progress)


class ProjectCompleteView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.projects.complete"]}

    def post(self, request, project_id):
        project = project_service.complete_project(
            company=request.company, actor=request.user, membership=request.company_membership,
            project_id=project_id,
        )
        return Response(ProjectReadSerializer(project).data)


class ProjectArchiveView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"POST": ["project_management.projects.archive"]}

    def post(self, request, project_id):
        project = project_service.archive_project(
            company=request.company, actor=request.user, membership=request.company_membership,
            project_id=project_id,
        )
        return Response(ProjectReadSerializer(project).data)


def _scope_for(request):
    return monitoring.build_scope(
        company=request.company, membership=request.company_membership, actor=request.user,
    )


class CalendarView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.calendar.view"]}

    def get(self, request):
        start = monitoring.parse_date_param(request.query_params.get("start", ""), "start")
        end = monitoring.parse_date_param(request.query_params.get("end", ""), "end")
        if start is None or end is None:
            return Response({"detail": "Start and end dates are required."}, status=status.HTTP_400_BAD_REQUEST)
        data = monitoring.calendar(
            _scope_for(request), start=start, end=end,
            project_id=request.query_params.get("project_id", ""),
            status=request.query_params.get("status", ""),
        )
        return Response(data)


class WorkloadView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.workload.view"]}

    def get(self, request):
        after, before = monitoring.date_range_params(request.query_params)
        scope = _scope_for(request)
        memberships, tasks, projects = monitoring.workload_memberships(
            scope, project_id=request.query_params.get("project_id", ""),
            due_after=after, due_before=before,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(memberships, request, view=self)
        return paginator.get_paginated_response(
            monitoring.workload_rows(scope, page, tasks=tasks, projects=projects),
        )


class ReportProjectProgressView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.reports.view"]}

    def get(self, request):
        after, before = monitoring.date_range_params(request.query_params)
        scope = _scope_for(request)
        projects, tasks = monitoring.report_project_progress(
            scope, project_id=request.query_params.get("project_id", ""),
            status=request.query_params.get("status", ""), due_after=after, due_before=before,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(projects, request, view=self)
        response = paginator.get_paginated_response(monitoring.report_project_rows(scope, page, tasks))
        response.data["task_scope"] = scope.task_scope
        return response


class ReportTaskStatusView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.reports.view"]}

    def get(self, request):
        after, before = monitoring.date_range_params(request.query_params)
        tasks, summary = monitoring.report_task_status(
            _scope_for(request), project_id=request.query_params.get("project_id", ""),
            status=request.query_params.get("status", ""),
            assignee_id=request.query_params.get("assignee_membership_id", ""),
            due_after=after, due_before=before,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(tasks, request, view=self)
        response = paginator.get_paginated_response([monitoring.task_brief(task) for task in page])
        response.data["summary"] = summary
        return response


class ReportEmployeeWorkloadView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.reports.view"]}

    def get(self, request):
        after, before = monitoring.date_range_params(request.query_params)
        scope = _scope_for(request)
        memberships, tasks, projects = monitoring.workload_memberships(
            scope, project_id=request.query_params.get("project_id", ""),
            due_after=after, due_before=before,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(memberships, request, view=self)
        return paginator.get_paginated_response(
            monitoring.workload_rows(scope, page, tasks=tasks, projects=projects),
        )


class ReportOverdueTasksView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.reports.view"]}

    def get(self, request):
        after, before = monitoring.date_range_params(request.query_params)
        tasks, summary = monitoring.report_overdue_tasks(
            _scope_for(request), project_id=request.query_params.get("project_id", ""),
            assignee_id=request.query_params.get("assignee_membership_id", ""),
            due_after=after, due_before=before,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(tasks, request, view=self)
        response = paginator.get_paginated_response([monitoring.task_brief(task) for task in page])
        response.data["summary"] = summary
        return response


class ReportSubmissionsView(APIView):
    module_key = "project_management"
    permission_classes = [HasProjectManagementPermission]
    permission_any_map = {"GET": ["project_management.reports.view"]}

    def get(self, request):
        submitted_after = monitoring.parse_date_param(request.query_params.get("submitted_after", ""), "submitted_after")
        submitted_before = monitoring.parse_date_param(request.query_params.get("submitted_before", ""), "submitted_before")
        if submitted_after and submitted_before and submitted_before < submitted_after:
            return Response({"submitted_before": "The end date cannot be earlier than the start date."}, status=status.HTTP_400_BAD_REQUEST)
        submissions, summary = monitoring.report_submissions(
            _scope_for(request), project_id=request.query_params.get("project_id", ""),
            state=request.query_params.get("state", ""),
            submitted_after=submitted_after, submitted_before=submitted_before,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(submissions, request, view=self)
        response = paginator.get_paginated_response([monitoring.submission_row(row) for row in page])
        response.data["summary"] = summary
        return response
