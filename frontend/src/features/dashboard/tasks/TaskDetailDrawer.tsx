import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, MessageSquare, RotateCcw } from "lucide-react";
import { type FormEvent, useState } from "react";

import {
  Button,
  Drawer,
  FormField,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type { PaginatedResponse } from "@/types/common";
import {
  type CreateTaskCommentPayload,
  type CreateTimeLogPayload,
  TASK_STATUS_LABELS,
  type TaskCommentItem,
  type TaskItem,
  type TaskStatus,
  type TimeLogItem,
  type TransitionTaskPayload,
} from "@/types/tasks";

interface TaskDetailDrawerProps {
  task: TaskItem | null;
  onClose: () => void;
  onTaskUpdated: (updated: TaskItem) => void;
}

export function TaskDetailDrawer({ task, onClose, onTaskUpdated }: TaskDetailDrawerProps) {
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const canReviewOrApprove =
    user?.role === "MANAGING_PARTNER" || user?.role === "PARTNER" || user?.role === "MANAGER";

  const [transitionNote, setTransitionNote] = useState("");
  const [transitionError, setTransitionError] = useState<string | null>(null);

  const [commentBody, setCommentBody] = useState("");
  const [isInternal, setIsInternal] = useState(true);
  const [commentError, setCommentError] = useState<string | null>(null);

  const [logDate, setLogDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [minutes, setMinutes] = useState("30");
  const [logNotes, setLogNotes] = useState("");
  const [logError, setLogError] = useState<string | null>(null);

  const commentsQuery = useQuery({
    queryKey: ["tasks", task?.id, "comments"],
    queryFn: () =>
      apiRequest<PaginatedResponse<TaskCommentItem>>(`/tasks/${task!.id}/comments/?page_size=100`),
    enabled: Boolean(task),
  });

  const timeLogsQuery = useQuery({
    queryKey: ["tasks", task?.id, "time-logs"],
    queryFn: () =>
      apiRequest<PaginatedResponse<TimeLogItem>>(`/tasks/${task!.id}/time-logs/?page_size=100`),
    enabled: Boolean(task),
  });

  const transitionMutation = useMutation({
    mutationFn: (payload: TransitionTaskPayload) =>
      apiRequest<TaskItem>(`/tasks/${task!.id}/transition/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (updated) => {
      setTransitionError(null);
      setTransitionNote("");
      onTaskUpdated(updated);
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: (err) => {
      setTransitionError(
        err instanceof ApiClientError ? err.envelope.message : "State transition failed."
      );
    },
  });

  const commentMutation = useMutation({
    mutationFn: (payload: CreateTaskCommentPayload) =>
      apiRequest<TaskCommentItem>(`/tasks/${task!.id}/comments/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setCommentError(null);
      setCommentBody("");
      void queryClient.invalidateQueries({ queryKey: ["tasks", task?.id, "comments"] });
    },
    onError: (err) => {
      setCommentError(
        err instanceof ApiClientError ? err.envelope.message : "Failed to add comment."
      );
    },
  });

  const timeLogMutation = useMutation({
    mutationFn: (payload: CreateTimeLogPayload) =>
      apiRequest<TimeLogItem>(`/tasks/${task!.id}/time-logs/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setLogError(null);
      setLogNotes("");
      void queryClient.invalidateQueries({ queryKey: ["tasks", task?.id, "time-logs"] });
    },
    onError: (err) => {
      setLogError(
        err instanceof ApiClientError ? err.envelope.message : "Failed to log time."
      );
    },
  });

  const handleTransition = (nextStatus: TaskStatus) => {
    transitionMutation.mutate({ status: nextStatus, comment: transitionNote });
  };

  const handleCommentSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    commentMutation.mutate({ body: commentBody, is_internal: isInternal });
  };

  const handleTimeLogSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const parsedMinutes = Number.parseInt(minutes, 10);
    if (Number.isNaN(parsedMinutes) || parsedMinutes < 1) {
      setLogError("Minutes must be a positive integer.");
      return;
    }
    timeLogMutation.mutate({
      logged_date: logDate,
      minutes: parsedMinutes,
      notes: logNotes,
    });
  };

  const totalMinutes = (timeLogsQuery.data?.results ?? []).reduce(
    (sum, item) => sum + item.minutes,
    0
  );

  return (
    <Drawer
      open={Boolean(task)}
      onClose={onClose}
      title={task?.title ?? "Task Details"}
      subtitle={task ? `${task.client_org_name} • Due: ${task.due_date ?? "Unscheduled"}` : undefined}
      widthClass="max-w-2xl"
    >
      {task ? (
        <div className="space-y-6">
          {/* Metadata */}
          <div className="grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs">
            <div>
              <span className="text-slate-500">Internal Status:</span>{" "}
              <StatusBadge label={TASK_STATUS_LABELS[task.status]} tone="info" />
            </div>
            <div>
              <span className="text-slate-500">Client Portal Status:</span>{" "}
              <StatusBadge label={task.external_status} tone="neutral" />
            </div>
            <div>
              <span className="text-slate-500">Assignee:</span>{" "}
              <span className="font-medium text-slate-900">{task.assignee_email ?? "Unassigned"}</span>
            </div>
            <div>
              <span className="text-slate-500">Reviewer:</span>{" "}
              <span className="font-medium text-slate-900">{task.reviewer_email ?? "Unassigned"}</span>
            </div>
            <div>
              <span className="text-slate-500">Approver:</span>{" "}
              <span className="font-medium text-slate-900">{task.approver_email ?? "Pending"}</span>
            </div>
            <div>
              <span className="text-slate-500">Priority:</span>{" "}
              <span className="font-medium text-slate-900">{task.priority}</span>
            </div>
          </div>

          {task.description ? (
            <p className="text-sm text-slate-700">{task.description}</p>
          ) : null}

          {/* Maker-Checker Actions */}
          <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="text-sm font-semibold text-slate-900">Maker-Checker Workflow</h3>

            {transitionError ? (
              <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {transitionError}
              </p>
            ) : null}

            <input
              type="text"
              value={transitionNote}
              onChange={(e) => setTransitionNote(e.target.value)}
              placeholder="Optional transition note (saved as internal comment)..."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />

            <div className="flex flex-wrap gap-2">
              {task.status === "NOT_STARTED" ? (
                <Button
                  size="sm"
                  disabled={transitionMutation.isPending}
                  onClick={() => handleTransition("IN_PROGRESS")}
                >
                  Start Work
                </Button>
              ) : null}

              {task.status === "IN_PROGRESS" || task.status === "CHANGES_REQUESTED" ? (
                <Button
                  size="sm"
                  disabled={transitionMutation.isPending}
                  onClick={() => handleTransition("UNDER_REVIEW")}
                >
                  Submit for Review
                </Button>
              ) : null}

              {task.status === "UNDER_REVIEW" ? (
                canReviewOrApprove ? (
                  <>
                    <Button
                      size="sm"
                      disabled={transitionMutation.isPending}
                      onClick={() => handleTransition("APPROVED")}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={transitionMutation.isPending}
                      onClick={() => handleTransition("CHANGES_REQUESTED")}
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      Request Changes
                    </Button>
                  </>
                ) : (
                  <p className="text-xs text-amber-700">
                    Awaiting Manager or Partner review (Article Assistants cannot approve tasks).
                  </p>
                )
              ) : null}

              {task.status === "APPROVED" ? (
                canReviewOrApprove ? (
                  <Button
                    size="sm"
                    disabled={transitionMutation.isPending}
                    onClick={() => handleTransition("COMPLETED")}
                  >
                    Mark Completed
                  </Button>
                ) : (
                  <p className="text-xs text-slate-500">Approved; awaiting Manager/Partner closure.</p>
                )
              ) : null}

              {task.status === "COMPLETED" ? (
                <StatusBadge label="Task Completed" tone="success" />
              ) : null}
            </div>
          </section>

          {/* Comments */}
          <section className="space-y-3 border-t border-slate-200 pt-4">
            <div className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-brand-600" />
              <h3 className="text-sm font-semibold text-slate-900">Comments</h3>
            </div>

            {commentsQuery.isLoading ? (
              <LoadingSkeleton className="h-16 w-full" />
            ) : (commentsQuery.data?.results.length ?? 0) === 0 ? (
              <p className="text-xs text-slate-500">No comments yet.</p>
            ) : (
              <div className="space-y-2">
                {commentsQuery.data?.results.map((c) => (
                  <div
                    key={c.id}
                    className={`rounded-lg border p-3 text-xs ${
                      c.is_internal
                        ? "border-amber-200 bg-amber-50/50"
                        : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-800">{c.author_email}</span>
                      <StatusBadge
                        label={c.is_internal ? "Internal Only" : "Client Visible"}
                        tone={c.is_internal ? "warning" : "info"}
                      />
                    </div>
                    <p className="mt-1.5 text-slate-700">{c.body}</p>
                  </div>
                ))}
              </div>
            )}

            {commentError ? (
              <p className="text-xs text-rose-600">{commentError}</p>
            ) : null}

            <form onSubmit={handleCommentSubmit} className="space-y-2.5 rounded-lg bg-slate-50 p-3">
              <textarea
                rows={2}
                required
                value={commentBody}
                onChange={(e) => setCommentBody(e.target.value)}
                placeholder="Add a working note or client-facing update..."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
              />
              <div className="flex items-center justify-between">
                <label className="inline-flex items-center gap-2 text-xs text-slate-700">
                  <input
                    type="checkbox"
                    checked={isInternal}
                    onChange={(e) => setIsInternal(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  Internal staff comment (hidden from client portal)
                </label>
                <Button type="submit" size="sm" disabled={commentMutation.isPending}>
                  Post Comment
                </Button>
              </div>
            </form>
          </section>

          {/* Time Logs */}
          <section className="space-y-3 border-t border-slate-200 pt-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-brand-600" />
                <h3 className="text-sm font-semibold text-slate-900">Time Logs</h3>
              </div>
              <span className="text-xs font-medium text-slate-600">
                Total: {(totalMinutes / 60).toFixed(1)} hrs ({totalMinutes} mins)
              </span>
            </div>

            {timeLogsQuery.isLoading ? (
              <LoadingSkeleton className="h-12 w-full" />
            ) : (timeLogsQuery.data?.results.length ?? 0) > 0 ? (
              <div className="divide-y divide-slate-200 rounded-lg border border-slate-200">
                {timeLogsQuery.data?.results.map((entry) => (
                  <div
                    key={entry.id}
                    className="flex items-center justify-between px-3 py-2 text-xs"
                  >
                    <div>
                      <p className="font-medium text-slate-900">
                        {entry.user_email} • {entry.minutes} mins
                      </p>
                      <p className="text-slate-500">{entry.notes || "—"}</p>
                    </div>
                    <span className="text-slate-400">{entry.logged_date}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No time logged yet.</p>
            )}

            {logError ? <p className="text-xs text-rose-600">{logError}</p> : null}

            <form
              onSubmit={handleTimeLogSubmit}
              className="grid gap-2.5 rounded-lg bg-slate-50 p-3 sm:grid-cols-4"
            >
              <FormField label="Date" htmlFor="tl-date">
                <input
                  id="tl-date"
                  type="date"
                  required
                  value={logDate}
                  onChange={(e) => setLogDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </FormField>
              <FormField label="Minutes" htmlFor="tl-mins">
                <input
                  id="tl-mins"
                  type="number"
                  min={1}
                  max={1440}
                  required
                  value={minutes}
                  onChange={(e) => setMinutes(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </FormField>
              <div className="sm:col-span-2">
                <FormField label="Work Notes" htmlFor="tl-notes">
                  <div className="flex gap-2">
                    <input
                      id="tl-notes"
                      type="text"
                      value={logNotes}
                      onChange={(e) => setLogNotes(e.target.value)}
                      placeholder="Reconciled purchase register..."
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    />
                    <Button type="submit" size="sm" disabled={timeLogMutation.isPending}>
                      Log
                    </Button>
                  </div>
                </FormField>
              </div>
            </form>
          </section>
        </div>
      ) : null}
    </Drawer>
  );
}
