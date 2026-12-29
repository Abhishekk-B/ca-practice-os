export type TaskStatus =
  | "NOT_STARTED"
  | "IN_PROGRESS"
  | "UNDER_REVIEW"
  | "CHANGES_REQUESTED"
  | "APPROVED"
  | "COMPLETED";

export type ExternalTaskStatus = "DOCUMENTS_PENDING" | "IN_PROGRESS" | "COMPLETED";

export type TaskPriority = "LOW" | "MEDIUM" | "HIGH" | "URGENT";

export const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  NOT_STARTED: "Not Started",
  IN_PROGRESS: "In Progress",
  UNDER_REVIEW: "Under Review",
  CHANGES_REQUESTED: "Changes Requested",
  APPROVED: "Approved",
  COMPLETED: "Completed",
};

export const TASK_PRIORITY_LABELS: Record<TaskPriority, string> = {
  LOW: "Low",
  MEDIUM: "Medium",
  HIGH: "High",
  URGENT: "Urgent",
};

export interface TaskItem {
  id: string;
  client_org: string;
  client_org_name: string;
  compliance_event: string | null;
  title: string;
  description: string;
  assignee: string | null;
  assignee_email: string | null;
  reviewer: string | null;
  reviewer_email: string | null;
  approver: string | null;
  approver_email: string | null;
  status: TaskStatus;
  external_status: ExternalTaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface CreateTaskPayload {
  client_org_id: string;
  compliance_event_id?: string | null;
  title: string;
  description?: string;
  assignee_id?: string | null;
  reviewer_id?: string | null;
  priority: TaskPriority;
  due_date?: string | null;
}

export interface TransitionTaskPayload {
  status: TaskStatus;
  comment?: string;
}

export interface TaskCommentItem {
  id: string;
  task: string;
  author: string;
  author_email: string;
  body: string;
  is_internal: boolean;
  created_at: string;
}

export interface CreateTaskCommentPayload {
  body: string;
  is_internal: boolean;
}

export interface TimeLogItem {
  id: string;
  task: string;
  user: string;
  user_email: string;
  logged_date: string;
  minutes: number;
  notes: string;
  created_at: string;
}

export interface CreateTimeLogPayload {
  logged_date: string;
  minutes: number;
  notes?: string;
}
