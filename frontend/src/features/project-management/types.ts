export type ProjectStatus = "planned" | "active" | "on_hold" | "completed" | "cancelled" | "archived";
export type ProjectType = "internal" | "client";
export type ProjectPriority = "low" | "medium" | "high" | "urgent";

export interface Project {
  id: string;
  code: string;
  name: string;
  description: string;
  project_type: ProjectType;
  client_reference: string;
  manager_membership_id: number | null;
  default_submission_policy_id: number | null;
  default_submission_policy_name: string | null;
  manager_name: string | null;
  start_date: string | null;
  due_date: string | null;
  completed_at: string | null;
  priority: ProjectPriority;
  status: ProjectStatus;
  member_count: number;
  created_by_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectMember {
  membership_id: number;
  name: string;
  email: string | null;
  joined_at: string;
  added_by_id: number | null;
}

export interface EligibleProjectMember {
  id: number;
  name: string;
  email: string;
}

export interface ProjectPage {
  count: number;
  next: string | null;
  previous: string | null;
  results: Project[];
}

export interface TaskMetrics {
  total: number;
  pending: number;
  in_progress: number;
  awaiting_review: number;
  requiring_changes: number;
  completed: number;
  cancelled: number;
  open: number;
  overdue: number;
  upcoming: number;
  progress_percent: number;
}

export interface TaskBrief {
  id: string;
  code: string;
  title: string;
  status: TaskStatus;
  priority: ProjectPriority;
  due_date: string | null;
  project_id: string;
  project_name: string;
  project_code: string;
  assignee_name: string | null;
}

export interface ProjectOverview {
  total: number;
  by_status: Record<ProjectStatus, number>;
  today?: string;
  upcoming_until?: string;
  tasks?: TaskMetrics;
  upcoming?: TaskBrief[];
}

export interface WorkloadRow {
  membership_id: number;
  name: string;
  email: string;
  assigned_projects: number;
  active_tasks: number;
  awaiting_review: number;
  requiring_changes: number;
  completed: number;
  overdue: number;
  upcoming: number;
}

export interface ProjectProgress {
  today: string;
  upcoming_until: string;
  tasks: TaskMetrics;
  overdue: TaskBrief[];
  upcoming: TaskBrief[];
  member_workload: WorkloadRow[] | null;
  member_workload_visible: boolean;
}

export interface CalendarItem {
  kind: "task" | "project";
  id: string;
  code: string;
  title: string;
  date: string;
  status: string;
  priority: ProjectPriority;
  project_id: string;
  project_name: string;
  assignee_name: string | null;
}

export interface CalendarResponse {
  start: string;
  end: string;
  today: string;
  items: CalendarItem[];
  upcoming: TaskBrief[];
  overdue: TaskBrief[];
}

export interface ProjectProgressRow {
  project_id: string;
  code: string;
  name: string;
  status: ProjectStatus;
  due_date: string | null;
  total_tasks: number;
  completed_tasks: number;
  progress_percent: number;
  pending: number;
  in_progress: number;
  awaiting_review: number;
  requiring_changes: number;
  overdue: number;
  upcoming: number;
}

export interface SubmissionReportRow {
  id: number;
  task_id: string;
  task_code: string;
  task_title: string;
  project_id: string;
  project_name: string;
  subject_name: string | null;
  version: number;
  status: "draft" | "submitted";
  review_decision: "approved" | "changes_requested" | null;
  submitted_at: string | null;
  decided_at: string | null;
}

export interface SubmissionReportSummary {
  draft: number;
  awaiting_review: number;
  approved: number;
  changes_requested: number;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type TaskStatus = "todo" | "in_progress" | "in_review" | "completed" | "cancelled";
export interface Task {
  id: string;
  code: string;
  project_id: string;
  project_name: string;
  title: string;
  description: string;
  assignee_membership_id: number;
  submission_policy_id: number | null;
  submission_policy_snapshot: SubmissionPolicySnapshot;
  reviewer_membership_id: number | null;
  reviewer_name: string | null;
  assignee_name: string;
  assigned_by_name: string | null;
  priority: ProjectPriority;
  status: TaskStatus;
  start_date: string | null;
  due_date: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export type EvidenceType = "description" | "image" | "document" | "video" | "external_link";
export interface SubmissionPolicySnapshot {
  policy_id: number | null;
  version: number;
  name: string;
  source?: "task" | "project" | "company" | "system";
  allowed_evidence_types: EvidenceType[];
  required_evidence_types: EvidenceType[];
  requirement_groups: { types: EvidenceType[]; minimum: number }[];
  minimum_description_length: number;
  maximum_attachment_count: number;
  maximum_file_size_bytes: Record<string, number>;
  review_required: boolean;
  reviewer_rule: "project_manager" | "explicitly_assigned";
}
export interface SubmissionPolicy extends Omit<SubmissionPolicySnapshot, "source"> {
  id: number;
  description: string;
  is_active: boolean;
  is_company_default: boolean;
  maximum_image_size_bytes: number;
  maximum_document_size_bytes: number;
  maximum_video_size_bytes: number;
  created_by_name: string | null;
  created_at: string;
  updated_at: string;
}
export interface TaskSubmissionAttachment {
  id: number;
  evidence_type: "image" | "document" | "video";
  original_filename: string;
  validated_content_type: string;
  file_size: number;
  validation_status: string;
  created_at: string;
  download_url: string | null;
}
export interface TaskSubmissionLink { id: number; url: string; created_at: string }
export interface TaskSubmission {
  id: number;
  task_id: string;
  version: number;
  submitter_membership_id: number;
  subject_membership_id: number;
  reviewer_membership_id: number | null;
  description: string;
  status: "draft" | "submitted";
  policy_id: number | null;
  policy_snapshot: SubmissionPolicySnapshot;
  attachments: TaskSubmissionAttachment[];
  links: TaskSubmissionLink[];
  review: SubmissionReview | null;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
}
export interface TaskPage {
  count: number;
  next: string | null;
  previous: string | null;
  results: Task[];
  summary?: TaskPageSummary;
}

export type TaskBucket = "all" | "todo" | "in_progress" | "in_review" | "changes_requested" | "completed" | "overdue" | "upcoming";

export interface TaskPageSummary extends Partial<TaskMetrics> {
  counts: Record<TaskStatus, number>;
  total_non_cancelled: number;
  today?: string;
}
export interface TaskSummary {
  scope: "own" | "project";
  counts: Record<TaskStatus, number>;
  total_non_cancelled: number;
  progress_percent: number;
  metrics?: TaskMetrics;
  today?: string;
  upcoming_until?: string;
}

export interface SubmissionReview {
  decision: "approved" | "changes_requested";
  feedback: string;
  reviewer_membership_id: number;
  decided_at: string;
}
export interface ReviewQueueItem {
  submission_id: number;
  task_id: string;
  task_code: string;
  task_title: string;
  project_id: string;
  project_name: string;
  employee_name: string;
  version: number;
  submitted_at: string;
  reviewer_membership_id: number | null;
  can_decide: boolean;
}
export interface ReviewQueuePage {
  count: number;
  next: string | null;
  previous: string | null;
  results: ReviewQueueItem[];
}
export interface TaskComment {
  id: number;
  task_id: string;
  author_membership_id: number;
  author_name: string;
  body: string;
  attachments: TaskCommentAttachment[];
  created_at: string;
  updated_at: string;
}
export interface TaskCommentAttachment {
  id: number;
  evidence_type: "image" | "document" | "video";
  original_filename: string;
  validated_content_type: string;
  file_size: number;
  created_at: string;
  download_url: string | null;
}
export interface TaskActivityEntry {
  timestamp: string;
  action: string;
  actor_name: string;
  detail: Record<string, unknown>;
}
