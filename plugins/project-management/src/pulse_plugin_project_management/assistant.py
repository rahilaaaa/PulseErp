"""Project Management answers for the Pulse assistant. Every tool is read-only."""
from datetime import datetime, time, timedelta

from django.db.models import Q
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.assistant.answers import MAX_ROWS, answer, ask, day, list_card, notice, plural, span, stats_card, target
from apps.assistant.periods import PeriodArgs, period_of
from apps.assistant.privacy import match_names
from apps.assistant.registry import Article, Tool

from . import repositories
from .dates import company_zone
from .models import Project, Task, TaskSubmissionReview
from .services import projects as project_service
from .services import reviews, tasks as task_service
from .services.locking import OPEN_PROJECT_STATUSES
from .services.workspace import Workspace

P = "project_management."
VIEW_OWN, VIEW_PROJECT, VIEW_ALL = P + "tasks.view_own", P + "tasks.view_project", P + "tasks.view_all"
ANY_TASK = (VIEW_OWN, VIEW_PROJECT, VIEW_ALL)
ANY_PROJECT = (P + "projects.view_own", P + "projects.view_all")
NOT_FOUND = "I couldn’t find a {} you can access with that name."
BUCKET_WORDS = {
    "all": "", "todo": "pending", "in_progress": "in-progress", "in_review": "in-review",
    "changes_requested": "changes-requested", "completed": "completed", "overdue": "overdue",
    "upcoming": "upcoming", "open": "open",
}
PROJECT_HELP = "Project name or placeholder, only when the question names a project."


class TaskArgs(PeriodArgs):
    bucket = serializers.ChoiceField(repositories.TASK_BUCKETS, required=False, help_text=(
        "todo means pending or not started; open means unfinished; upcoming means due in the next 7 days."))
    project = serializers.CharField(required=False, max_length=200, help_text=PROJECT_HELP)


class ProjectArgs(serializers.Serializer):
    project = serializers.CharField(required=False, max_length=200, help_text=PROJECT_HELP)


class ProjectListArgs(serializers.Serializer):
    status = serializers.ChoiceField(Project.Status.values, required=False)


class TaskDetailArgs(serializers.Serializer):
    task = serializers.CharField(max_length=255, help_text="Task title, code or placeholder.")


class ReviewArgs(serializers.Serializer):
    only_mine = serializers.BooleanField(required=False, help_text="True when only reviews waiting for this person are wanted.")


def _who(ctx):
    return {"company": ctx.company, "membership": ctx.membership, "actor": ctx.user}


def _pick(rows, value, arg, noun, *fields):
    """One record from an already-authorized queryset, or the answer to give instead."""
    if value.startswith("id:"):
        row = rows.filter(pk=value[3:]).first()
        return (row, None) if row else (None, answer(NOT_FOUND.format(noun)))
    for lookup in ("iexact", "icontains"):
        where = Q()
        for name in fields:
            where |= Q(**{f"{name}__{lookup}": value.strip()})
        found = list(rows.filter(where).order_by(fields[0], "pk").distinct()[:MAX_ROWS])
        if len(found) == 1:
            return found[0], None
        if found:
            return None, ask(arg, f"Which {noun} do you mean?", [
                (f"{getattr(row, fields[0])} ({row.code})", f"id:{row.pk}") for row in found])
    return None, answer(NOT_FOUND.format(noun))


def _choose_project(ctx, args):
    """A visible project. Asks when the question did not name one."""
    rows = project_service.list_projects(**_who(ctx))
    if args.get("project"):
        return _pick(rows, args["project"], "project", "project", "name", "code")
    options = list(rows.order_by("name", "pk")[:MAX_ROWS])
    if not options:
        return None, answer("You have no projects to choose from.")
    return None, ask("project", "Which project?", [(f"{row.name} ({row.code})", f"id:{row.pk}") for row in options])


def _name(membership):
    if membership is None:
        return "Former member"
    return " ".join(filter(None, (membership.user.first_name, membership.user.last_name))) or "Unnamed member"


def _task_row(task, *, project=True, assignee=False):
    detail = [task.project.name] if project else []
    if assignee:
        detail.append(_name(task.assignee))
    detail += [f"Due {day(task.due_date)}" if task.due_date else "No due date", f"{task.get_priority_display()} priority"]
    return {"title": task.title, "detail": " · ".join(detail), "badge": task.get_status_display(), "target": target("task", task.pk)}


def _filters(ctx, args):
    """Service filters and extra completion dates. A period means due date, except for completed tasks."""
    start, end = period_of(args, ctx.today)
    bucket = args.get("bucket") or ("open" if start else "all")
    if start and bucket == "completed":
        zone = company_zone(ctx.company)
        return bucket, {}, {
            "completed_at__gte": datetime.combine(start, time.min, zone),
            "completed_at__lt": datetime.combine(end + timedelta(days=1), time.min, zone),
        }, (start, end)
    return bucket, {"due_after": start or "", "due_before": end or ""}, {}, (start, end)


def _sentence(total, bucket, dates, whose):
    noun = f"{BUCKET_WORDS[bucket]} task".strip()
    count = plural(total, noun) if total else f"No {noun}s"
    when = f"{'finished' if bucket == 'completed' else 'due'} {span(*dates)}" if dates[0] else ""
    return " ".join(filter(None, (count, when, whose))) + "."


def _task_answer(ctx, args, tasks, bucket, dates, *, whose, scope, page, project=True, assignee=False):
    total = tasks.count()
    rows = [_task_row(task, project=project, assignee=assignee)
            for task in tasks.select_related("project", "assignee__user")[:MAX_ROWS]]
    return answer(_sentence(total, bucket, dates, whose), scope=scope, cards=[list_card(rows, total, page)], args=args)


def _task_list(ctx, args, *, mine):
    bucket, due, finished, dates = _filters(ctx, args)
    project_id = ""
    if args.get("project"):
        visible, _summary = task_service.list_tasks(**_who(ctx), mine=mine)
        rows = Project.objects.filter(company=ctx.company, pk__in=visible.order_by().values("project_id"))
        if ctx.has(*ANY_PROJECT):
            rows = Project.objects.filter(Q(pk__in=rows.values("pk")) | Q(
                pk__in=project_service.list_projects(**_who(ctx)).order_by().values("pk")))
        project, reply = _pick(rows, args["project"], "project", "project", "name", "code")
        if reply:
            return reply
        project_id, args = project.pk, {**args, "project": f"id:{project.pk}"}
    tasks, _summary = task_service.list_tasks(**_who(ctx), mine=mine, bucket=bucket, project_id=project_id, **due)
    if finished:
        tasks = tasks.filter(**finished)
    if mine:
        return _task_answer(ctx, args, tasks, bucket, dates, whose="assigned to you", scope="Your tasks", page="my-tasks")
    if ctx.has(VIEW_ALL):
        scope = "All company tasks"
    else:
        scope = "Tasks in your projects" + (", and tasks assigned to you" if ctx.has(VIEW_OWN) else "")
    page = "task-board" if ctx.has(P + "board.view") else "projects"
    return _task_answer(ctx, args, tasks, bucket, dates, whose="", scope=scope, page=page, assignee=True)


def _my_tasks(ctx, args):
    return _task_list(ctx, args, mine=True)


def _team_tasks(ctx, args):
    return _task_list(ctx, args, mine=False)


def _project_scope(summary):
    return "All tasks in this project" if summary["scope"] == "project" else "Your tasks in this project"


def _project_tasks(ctx, args):
    project, reply = _choose_project(ctx, args)
    if reply:
        return reply
    summary, tasks = task_service.project_task_summary(**_who(ctx), project_id=project.pk)
    bucket, due, finished, dates = _filters(ctx, args)
    tasks = repositories.filter_task_bucket(tasks, bucket, today=summary["today"], window_end=summary["upcoming_until"])
    tasks = repositories.filter_tasks(tasks, **due).filter(**finished)
    result = _task_answer(ctx, {**args, "project": f"id:{project.pk}"}, repositories.order_tasks(tasks, "due_date"), bucket, dates,
                          whose=f"in {project.name}", scope=_project_scope(summary), page="projects",
                          project=False, assignee=summary["scope"] == "project")
    return result


def _project_progress(ctx, args):
    project, reply = _choose_project(ctx, args)
    if reply:
        return reply
    summary, _tasks = task_service.project_task_summary(**_who(ctx), project_id=project.pk)
    totals = summary["metrics"]
    return answer(
        f"{project.name} is {totals['progress_percent']}% complete: {totals['completed']} of {plural(totals['total'], 'task')} finished.",
        scope=_project_scope(summary), args={"project": f"id:{project.pk}"},
        cards=[
            stats_card([
                ("Pending", totals["pending"]), ("In progress", totals["in_progress"]), ("In review", totals["awaiting_review"]),
                ("Changes requested", totals["requiring_changes"]), ("Completed", totals["completed"]), ("Overdue", totals["overdue"]),
            ]),
            list_card([_project_row(project)], 1),
        ],
    )


def _project_row(project):
    due = f"Due {day(project.due_date)}" if project.due_date else "No due date"
    return {"title": project.name, "detail": f"{project.code} · {due}", "badge": project.get_status_display(),
            "target": target("project", project.pk)}


def _my_projects(ctx, args):
    rows = project_service.list_projects(**_who(ctx), status=args.get("status", ""))
    total = rows.count()
    label = Project.Status(args["status"]).label.lower() + " project" if args.get("status") else "project"
    return answer(plural(total, label) + "." if total else f"No {label}s.",
                  scope="All company projects" if ctx.has(P + "projects.view_all") else "Your projects",
                  cards=[list_card([_project_row(row) for row in rows.order_by("name", "pk")[:MAX_ROWS]], total, "projects")])


NEXT_STEPS = (("start", "Start task"), ("submit", "Submit work"), ("edit", "Edit task"))


def _task_details(ctx, args):
    visible, _summary = task_service.list_tasks(**_who(ctx))
    task, reply = _pick(visible, args["task"], "task", "task", "title", "code")
    if reply:
        return reply
    workspace = Workspace(company=ctx.company, actor=ctx.user, membership=ctx.membership, task_id=task.pk)
    task, actions = workspace.task, workspace.actions()
    steps = [label for key, label in NEXT_STEPS if actions[key]]
    if workspace.pending():
        steps.append("Review work")
    cards = [
        list_card([_task_row(task, assignee=True)], 1),
        stats_card([("Status", task.get_status_display()), ("Priority", task.get_priority_display()),
                    ("Start", day(task.start_date)), ("Due", day(task.due_date))]),
    ]
    if steps:
        cards.append(notice("You can now: " + ", ".join(steps) + ". Open the task to continue."))
    return answer(f"{task.title} is {task.get_status_display().lower()}.", scope=f"Task {task.code}",
                  cards=cards, args={"task": f"id:{task.pk}"})


def _openable(ctx, task_ids):
    """Which of these tasks this caller may open."""
    if not ctx.has(*ANY_TASK):
        return set()
    visible = repositories.visible_tasks(company=ctx.company, membership=ctx.membership, view_own=ctx.has(VIEW_OWN),
                                         view_project=ctx.has(VIEW_PROJECT), view_all=ctx.has(VIEW_ALL))
    return set(visible.filter(pk__in=task_ids).values_list("pk", flat=True))


def _submission_rows(ctx, submissions, describe):
    links = _openable(ctx, [item.task_id for item in submissions])
    rows = []
    for item in submissions:
        detail, badge = describe(item)
        row = {"title": item.task.title, "detail": f"{item.task.project.name} · Version {item.version} · {detail}", "badge": badge}
        if item.task_id in links:
            row["target"] = target("task", item.task_id)
        rows.append(row)
    return rows


def _pending_reviews(ctx, args):
    visible = reviews.list_pending_reviews(company=ctx.company, actor=ctx.user, membership=ctx.membership)
    waiting = visible.none()
    if ctx.has(P + "submissions.review"):
        # The same conditions decide_submission applies to the assigned reviewer.
        in_project = repositories.visible_projects(company=ctx.company, membership=ctx.membership, view_all=False)
        waiting = visible.filter(
            reviewer_membership_id_snapshot=ctx.membership.pk, task__status=Task.Status.IN_REVIEW,
            task__project__status__in=OPEN_PROJECT_STATUSES, task__project__in=in_project.order_by().values("pk"),
        ).exclude(subject_membership_id_snapshot=ctx.membership.pk).exclude(submitter_membership_id_snapshot=ctx.membership.pk)
    mine = set(waiting.values_list("pk", flat=True))
    rows = waiting if args.get("only_mine") else visible

    def describe(item):
        submitted = day(item.submitted_at.astimezone(company_zone(ctx.company)).date())
        return f"{_name(item.subject)} · Submitted {submitted}", "Waiting for you" if item.pk in mine else "Another reviewer"

    total = rows.count()
    message = f"{plural(len(mine), 'review')} waiting for you."
    if not args.get("only_mine") and total > len(mine):
        message += f" {total} pending in total that you can see."
    return answer(message, scope="Reviews waiting for you" if args.get("only_mine") else "Reviews you can see",
                  cards=[list_card(_submission_rows(ctx, list(rows[:MAX_ROWS]), describe), total, "task-reviews")])


def _my_submissions(ctx, args):
    rows = repositories.my_submissions(company=ctx.company, membership=ctx.membership)
    zone = company_zone(ctx.company)
    start, end = period_of(args, ctx.today)
    if start:
        rows = rows.filter(submitted_at__gte=datetime.combine(start, time.min, zone),
                           submitted_at__lt=datetime.combine(end + timedelta(days=1), time.min, zone))

    def describe(item):
        review = getattr(item, "review", None)
        badge = TaskSubmissionReview.Decision(review.decision).label if review else "Awaiting review"
        return f"Submitted {day(item.submitted_at.astimezone(zone).date())}", badge

    total = rows.count()
    when = f" from {span(start, end)}" if start else ""
    return answer(plural(total, "submission") + f"{when}." if total else f"No submissions{when}.", scope="Your submitted work",
                  cards=[list_card(_submission_rows(ctx, list(rows[:MAX_ROWS]), describe), total, "my-tasks")])


def _open_task(ctx, pk):
    try:
        return _task_row(task_service.get_task(**_who(ctx), task_id=pk))
    except (NotFound, PermissionDenied):
        return None


def _open_project(ctx, pk):
    try:
        return _project_row(project_service.get_project(**_who(ctx), project_id=pk))
    except (NotFound, PermissionDenied):
        return None


def find_names(company, text):
    """Project names and complete task titles found in a question, so they can be hidden."""
    yield from (("PROJECT", part) for part in match_names(text, Project.objects.filter(company=company), "name"))
    yield from (("TASK", part) for part in match_names(text, Task.objects.filter(project__company=company), "title", whole=True))


RECORDS = {"task": _open_task, "project": _open_project}
PAGES = {
    "my-tasks": "My Tasks", "project-overview": "Project Overview", "projects": "Projects", "my-projects": "My Projects",
    "task-reviews": "Task Reviews", "calendar": "Calendar", "reports": "Reports", "task-board": "Task Board",
    "submission-policies": "Submission Policies",
}

TOOLS = (
    Tool("pm.my_tasks", "List tasks assigned to the person asking. A period means the due date, or the finish date for completed tasks.",
         TaskArgs, (VIEW_OWN,), _my_tasks, prompts=(
             ("What are my tasks today?", {"period": "today", "bucket": "open"}),
             ("Which of my tasks are overdue?", {"bucket": "overdue"}),
             ("Show my pending tasks", {"bucket": "todo"}))),
    Tool("pm.team_tasks", "List tasks across the projects of the person asking, or the whole company if permitted. "
         "Use for team tasks and everyone's tasks when no single project is named.",
         TaskArgs, (VIEW_PROJECT, VIEW_ALL), _team_tasks, prompts=(("Show overdue tasks in my team's projects", {"bucket": "overdue"}),)),
    Tool("pm.project_tasks", "List the tasks of one project.", TaskArgs, ANY_TASK, _project_tasks),
    Tool("pm.project_progress", "Summarise the progress of one project: percentage complete and task counts.",
         ProjectArgs, ANY_TASK, _project_progress),
    Tool("pm.my_projects", "List the projects the person asking can see.", ProjectListArgs, ANY_PROJECT, _my_projects,
         prompts=(("Show my active projects", {"status": "active"}),)),
    Tool("pm.task_details", "Show the status, dates and next steps of one named task.", TaskDetailArgs, ANY_TASK, _task_details),
    Tool("pm.pending_reviews", "List submitted task work that is waiting for review.", ReviewArgs,
         (P + "submissions.review", P + "submissions.view_project", P + "submissions.view_all"), _pending_reviews,
         prompts=(("What is waiting for my review?", {"only_mine": True}),)),
    Tool("pm.my_submissions", "List the work the person asking has submitted, with review results. A period means the submission date.",
         PeriodArgs, (P + "submissions.view_own",), _my_submissions, prompts=(("Show my submission history", {}),)),
)

_WORKSPACE = "features/project-management/task-workspace/"
_DETAILS = "features/project-management/pages/ProjectDetailsPage.tsx"
HELP = (
    Article(
        id="create-project", title="Create a project", page="projects",
        keywords=("create project", "new project", "add project", "start project"),
        all_of=(P + "projects.create",), any_of=ANY_PROJECT,
        steps=("Open Projects.", "Select “New project”.", "Fill in the project details.", "Select “Create project”."),
        labels={"features/project-management/pages/ProjectsPage.tsx": ("New project", "Create project")},
    ),
    Article(
        id="create-task", title="Create and assign a task", page="projects",
        keywords=("create task", "new task", "add task", "assign task", "assign work"),
        all_of=(P + "tasks.create", P + "tasks.assign"), any_of=(P + "projects.manage_assigned", P + "projects.manage_all"),
        steps=("Open Projects and select the project.", "Select “Create task”.",
               "Enter the title and choose an assignee who is a member of the project.", "Select “Create task” to save."),
        labels={_DETAILS: ("Create task",)},
    ),
    Article(
        id="reassign-task", title="Change a task’s assignee or deadline", page="projects",
        keywords=("reassign", "reassign task", "change assignee", "change deadline", "change due date", "extend deadline", "edit task", "update task"),
        all_of=(), any_of=(P + "tasks.update", P + "tasks.reassign"),
        steps=("Open the task.", "Select “Edit task”.",
               "Change the assignee or due date. The assignee can’t be changed after work has been submitted.",
               "Select “Save changes”."),
        labels={_WORKSPACE + "Workspace.tsx": ("Edit task",), _WORKSPACE + "forms.tsx": ("Save changes",)},
    ),
    Article(
        id="submit-work", title="Submit work for a task", page="my-tasks",
        keywords=("submit work", "submit task", "submit", "complete task", "finish task", "start task", "upload work", "submission"),
        all_of=(VIEW_OWN, P + "submissions.create"), any_of=(),
        steps=("Open My Tasks and select the task.", "Select “Start task” if it has not been started.",
               "Select “Submit work” and add the requested evidence.",
               "Select “Submit work” to send it for review, or “Save draft” to finish later."),
        labels={_WORKSPACE + "Workspace.tsx": ("Start task",), _WORKSPACE + "SubmitWorkDialog.tsx": ("Submit work", "Save draft")},
    ),
    Article(
        id="review-work", title="Review submitted work", page="task-reviews",
        keywords=("review", "review work", "review task", "review submission", "approve work", "approve task", "approve submission", "request changes"),
        all_of=(P + "submissions.review",), any_of=(),
        steps=("Open Task Reviews and choose a submission assigned to you.", "Select “Review work” and check the evidence.",
               "Approve it, or request changes and explain what is needed."),
        labels={"features/project-management/pages/TaskReviewsPage.tsx": ("Review work",)},
    ),
)
