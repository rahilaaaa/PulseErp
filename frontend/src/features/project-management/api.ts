import api from "../../shared/api/axios";
import type {
  EligibleProjectMember,
  Project,
  ProjectMember,
  ProjectOverview,
  ProjectPage,
  Task,
  TaskPage,
  TaskSummary,
  SubmissionPolicy,
  TaskSubmission,
  ReviewQueuePage,
  TaskActivityEntry,
  TaskComment,
  CalendarResponse,
  ListResponse,
  ProjectProgress,
  ProjectProgressRow,
  SubmissionReportRow,
  SubmissionReportSummary,
  WorkloadRow,
  TaskBrief,
  TaskMetrics,
} from "./types";

const base = "/plugins/project-management";

export function getApiErrorMessage(error: unknown, fallback: string): string {
  const responseData = (error as { response?: { data?: unknown } } | null)?.response?.data;
  const collect = (value: unknown): string[] => {
    if (typeof value === "string") return [value];
    if (Array.isArray(value)) return value.flatMap(collect);
    if (value && typeof value === "object") return Object.values(value).flatMap(collect);
    return [];
  };
  const messages = collect(responseData).filter(Boolean);
  return messages.length ? messages.join(" ") : fallback;
}

export async function getProjects(params?: Record<string, string>) {
  return (await api.get<ProjectPage>(`${base}/projects/`, { params })).data;
}

export async function getProject(id: string) {
  return (await api.get<Project>(`${base}/projects/${id}/`)).data;
}

export async function createProject(payload: Record<string, unknown>) {
  return (await api.post<Project>(`${base}/projects/`, payload)).data;
}

export async function updateProject(id: string, payload: Record<string, unknown>) {
  return (await api.patch<Project>(`${base}/projects/${id}/`, payload)).data;
}

export async function getProjectMembers(id: string) {
  return (await api.get<ProjectMember[]>(`${base}/projects/${id}/members/`)).data;
}

export async function addProjectMember(id: string, membershipId: number) {
  return (await api.post<ProjectMember>(`${base}/projects/${id}/members/`, { membership_id: membershipId })).data;
}

export async function removeProjectMember(id: string, membershipId: number) {
  await api.delete(`${base}/projects/${id}/members/${membershipId}/`);
}

export async function getEligibleProjectMembers(projectId?: string) {
  return (await api.get<EligibleProjectMember[]>(`${base}/members/eligible/`, {
    params: projectId ? { project_id: projectId } : undefined,
  })).data;
}

export async function getProjectOverview() {
  return (await api.get<ProjectOverview>(`${base}/overview/`)).data;
}

export async function getProjectProgress(projectId: string) {
  return (await api.get<ProjectProgress>(`${base}/projects/${projectId}/progress/`)).data;
}

export async function completeProject(projectId: string) {
  return (await api.post<Project>(`${base}/projects/${projectId}/complete/`)).data;
}

export async function archiveProject(projectId: string) {
  return (await api.post<Project>(`${base}/projects/${projectId}/archive/`)).data;
}

export async function getCalendar(params: Record<string, string>) {
  return (await api.get<CalendarResponse>(`${base}/calendar/`, { params })).data;
}

export async function getWorkload(params?: Record<string, string>) {
  return (await api.get<ListResponse<WorkloadRow>>(`${base}/workload/`, { params })).data;
}

export async function getReportProjectProgress(params?: Record<string, string>) {
  return (await api.get<ListResponse<ProjectProgressRow>>(`${base}/reports/project-progress/`, { params })).data;
}

export async function getReportTaskStatus(params?: Record<string, string>) {
  return (await api.get<ListResponse<TaskBrief> & { summary: TaskMetrics & { counts: Record<string, number>; total_non_cancelled: number } }>(`${base}/reports/task-status/`, { params })).data;
}

export async function getReportEmployeeWorkload(params?: Record<string, string>) {
  return (await api.get<ListResponse<WorkloadRow>>(`${base}/reports/employee-workload/`, { params })).data;
}

export async function getReportOverdueTasks(params?: Record<string, string>) {
  return (await api.get<ListResponse<TaskBrief> & { summary: { count: number; as_of: string } }>(`${base}/reports/overdue-tasks/`, { params })).data;
}

export async function getReportSubmissions(params?: Record<string, string>) {
  return (await api.get<ListResponse<SubmissionReportRow> & { summary: SubmissionReportSummary }>(`${base}/reports/submissions/`, { params })).data;
}

export async function getTasks(params?: Record<string, string>) {
  return (await api.get<TaskPage>(`${base}/tasks/`, { params })).data;
}

export async function getTask(id: string) {
  return (await api.get<Task>(`${base}/tasks/${id}/`)).data;
}

export async function startTask(id: string) {
  return (await api.post<Task>(`${base}/tasks/${id}/start/`)).data;
}

export async function cancelTask(id: string) {
  return (await api.post<Task>(`${base}/tasks/${id}/cancel/`)).data;
}

export async function updateTask(id: string, payload: Record<string, unknown>) {
  return (await api.patch<Task>(`${base}/tasks/${id}/`, payload)).data;
}

export async function reassignTask(id: string, membershipId: number) {
  return (await api.post<Task>(`${base}/tasks/${id}/reassign/`, { assignee_membership_id: membershipId })).data;
}

export async function reopenTask(id: string) {
  return (await api.post<Task>(`${base}/tasks/${id}/reopen/`)).data;
}

export async function createProjectTask(projectId: string, payload: Record<string, unknown>) {
  return (await api.post<Task>(`${base}/projects/${projectId}/tasks/`, payload)).data;
}

export async function getProjectTasks(projectId: string, params?: Record<string, string>) {
  return (await api.get<TaskPage & { scope: string; summary: TaskSummary }>(`${base}/projects/${projectId}/tasks/`, { params })).data;
}

export async function getProjectTaskSummary(projectId: string) {
  return (await api.get<TaskSummary>(`${base}/projects/${projectId}/tasks/`, { params: { summary_only: "true" } })).data;
}

export async function changeProjectStatus(projectId: string, next: "active" | "on_hold") {
  return (await api.post<Project>(`${base}/projects/${projectId}/status/`, { status: next })).data;
}

export async function getSubmissionPolicies(params?: Record<string, string>) {
  return (await api.get<SubmissionPolicy[]>(`${base}/submission-policies/`, { params })).data;
}
export async function createSubmissionPolicy(payload: Record<string, unknown>) {
  return (await api.post<SubmissionPolicy>(`${base}/submission-policies/`, payload)).data;
}
export async function updateSubmissionPolicy(id: number, payload: Record<string, unknown>) {
  return (await api.patch<SubmissionPolicy>(`${base}/submission-policies/${id}/`, payload)).data;
}
export async function deactivateSubmissionPolicy(id: number) {
  return (await api.post<SubmissionPolicy>(`${base}/submission-policies/${id}/deactivate/`)).data;
}
export async function setCompanyDefaultSubmissionPolicy(policyId: number | null) {
  return (await api.post(`${base}/submission-policies/default/`, { policy_id: policyId })).data;
}
export async function setProjectSubmissionPolicy(projectId: string, policyId: number | null) {
  return (await api.post<Project>(`${base}/projects/${projectId}/submission-policy/`, { policy_id: policyId })).data;
}
export async function setTaskSubmissionPolicy(taskId: string, policyId: number | null, reviewerMembershipId?: number | null) {
  return (await api.post<Task>(`${base}/tasks/${taskId}/submission-policy/`, { policy_id: policyId, reviewer_membership_id: reviewerMembershipId })).data;
}
export async function getTaskSubmissions(taskId: string) {
  return (await api.get<TaskSubmission[]>(`${base}/tasks/${taskId}/submissions/`)).data;
}
export async function createTaskSubmissionDraft(taskId: string) {
  return (await api.post<TaskSubmission>(`${base}/tasks/${taskId}/submissions/`)).data;
}
export async function updateTaskSubmission(id: number, description: string) {
  return (await api.patch<TaskSubmission>(`${base}/submissions/${id}/`, { description })).data;
}
export async function addSubmissionFile(id: number, evidenceType: "image" | "document" | "video", file: File, onProgress?: (percent: number) => void) {
  const body = new FormData(); body.append("evidence_type", evidenceType); body.append("file", file);
  return (await api.post<TaskSubmission>(`${base}/submissions/${id}/attachments/`, body, {
    timeout: 300000,
    onUploadProgress: (event) => { if (event.total) onProgress?.(Math.round(event.loaded * 100 / event.total)); },
  })).data;
}
export async function removeSubmissionFile(id: number) {
  await api.delete(`${base}/attachments/${id}/`);
}
export async function getSubmissionFileBlob(id: number) {
  const response = await api.get<Blob>(`${base}/attachments/${id}/download/`, {
    responseType: "blob",
    timeout: 120000,
  });
  return response.data;
}
export async function downloadSubmissionFile(id: number, filename: string) {
  const url = URL.createObjectURL(await getSubmissionFileBlob(id));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 60000);
}
export async function addSubmissionLink(id: number, url: string) {
  return (await api.post(`${base}/submissions/${id}/links/`, { url })).data;
}
export async function removeSubmissionLink(id: number) {
  await api.delete(`${base}/submission-links/${id}/`);
}
export async function submitTaskSubmission(id: number) {
  return (await api.post<TaskSubmission>(`${base}/submissions/${id}/submit/`)).data;
}

export async function getSubmission(id: number) {
  return (await api.get<TaskSubmission>(`${base}/submissions/${id}/`)).data;
}
export async function getReviewQueue(params?: Record<string, string>) {
  return (await api.get<ReviewQueuePage>(`${base}/task-reviews/`, { params })).data;
}
export async function decideSubmission(id: number, payload: { decision: "approved" | "changes_requested"; feedback: string; version: number }) {
  return (await api.post<TaskSubmission>(`${base}/submissions/${id}/review/`, payload)).data;
}
export async function reassignReviewer(taskId: string, reviewerMembershipId: number) {
  return (await api.post<Task>(`${base}/tasks/${taskId}/reviewer/`, { reviewer_membership_id: reviewerMembershipId })).data;
}
export async function getTaskComments(taskId: string) {
  return (await api.get<TaskComment[]>(`${base}/tasks/${taskId}/comments/`)).data;
}
export async function addTaskComment(taskId: string, body: string, files: File[] = []) {
  const data = new FormData();
  data.append("body", body);
  for (const file of files) data.append("files", file);
  return (await api.post<TaskComment>(`${base}/tasks/${taskId}/comments/`, data, { timeout: 300000 })).data;
}
export async function getTaskCommentFileBlob(id: number) {
  return (await api.get<Blob>(`${base}/comment-attachments/${id}/download/`, { responseType: "blob", timeout: 120000 })).data;
}
export async function downloadTaskCommentFile(id: number, filename: string) {
  const url = URL.createObjectURL(await getTaskCommentFileBlob(id));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 60000);
}
export async function getTaskActivity(taskId: string) {
  return (await api.get<TaskActivityEntry[]>(`${base}/tasks/${taskId}/activity/`)).data;
}
