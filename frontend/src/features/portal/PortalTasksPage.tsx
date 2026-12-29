import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckSquare, MessageSquare } from "lucide-react";
import { type FormEvent, useState } from "react";

import {
  type BadgeTone,
  Button,
  Card,
  Drawer,
  EmptyState,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { PaginatedResponse } from "@/types/common";
import type { PortalTaskSummary } from "@/types/portal";
import type {
  CreateTaskCommentPayload,
  ExternalTaskStatus,
  TaskCommentItem,
} from "@/types/tasks";

const EXTERNAL_STATUS_LABELS: Record<ExternalTaskStatus, string> = {
  DOCUMENTS_PENDING: "Documents Pending",
  IN_PROGRESS: "In Progress",
  COMPLETED: "Completed",
};

const EXTERNAL_TONES: Record<ExternalTaskStatus, BadgeTone> = {
  DOCUMENTS_PENDING: "warning",
  IN_PROGRESS: "info",
  COMPLETED: "success",
};

export function PortalTasksPage() {
  const queryClient = useQueryClient();
  const [selectedTask, setSelectedTask] = useState<PortalTaskSummary | null>(null);
  const [commentBody, setCommentBody] = useState("");
  const [commentError, setCommentError] = useState<string | null>(null);

  const tasksQuery = useQuery({
    queryKey: ["portal", "tasks"],
    queryFn: () => apiRequest<PaginatedResponse<PortalTaskSummary>>("/tasks/?page_size=50"),
  });

  const commentsQuery = useQuery({
    queryKey: ["portal", "task-comments", selectedTask?.id],
    queryFn: () =>
      apiRequest<PaginatedResponse<TaskCommentItem>>(
        `/tasks/${selectedTask!.id}/comments/?page_size=100`
      ),
    enabled: Boolean(selectedTask),
  });

  const commentMutation = useMutation({
    mutationFn: (payload: CreateTaskCommentPayload) =>
      apiRequest<TaskCommentItem>(`/tasks/${selectedTask!.id}/comments/`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setCommentError(null);
      setCommentBody("");
      void queryClient.invalidateQueries({
        queryKey: ["portal", "task-comments", selectedTask?.id],
      });
    },
    onError: (err) => {
      setCommentError(
        err instanceof ApiClientError ? err.envelope.message : "Failed to send message."
      );
    },
  });

  const handleCommentSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    commentMutation.mutate({ body: commentBody, is_internal: false });
  };

  const tasks = tasksQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Active Filings &amp; Status</h2>
        <p className="text-sm text-slate-600">
          Track engagement milestones and exchange messages with your CA team.
        </p>
      </div>

      {tasksQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-12 w-full" />
          <LoadingSkeleton className="h-12 w-full" />
        </Card>
      ) : tasks.length === 0 ? (
        <EmptyState
          icon={<CheckSquare className="h-10 w-10" />}
          title="No active filings"
          description="Upcoming compliance filings and deliverables will appear here."
        />
      ) : (
        <Card className="overflow-hidden">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Filing / Deliverable</th>
                <th className="px-4 py-3">Organization</th>
                <th className="px-4 py-3">Target Date</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Updates</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {tasks.map((task) => (
                <tr key={task.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">{task.title}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{task.client_org_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{task.due_date ?? "—"}</td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={EXTERNAL_STATUS_LABELS[task.external_status]}
                      tone={EXTERNAL_TONES[task.external_status]}
                    />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setSelectedTask(task)}
                    >
                      <MessageSquare className="h-3.5 w-3.5" />
                      Messages
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Drawer
        open={Boolean(selectedTask)}
        onClose={() => setSelectedTask(null)}
        title={selectedTask?.title ?? "Filing Messages"}
        subtitle={
          selectedTask
            ? `${selectedTask.client_org_name} • ${EXTERNAL_STATUS_LABELS[selectedTask.external_status]}`
            : undefined
        }
      >
        {selectedTask ? (
          <div className="space-y-4">
            {commentsQuery.isLoading ? (
              <LoadingSkeleton className="h-16 w-full" />
            ) : (commentsQuery.data?.results.length ?? 0) === 0 ? (
              <p className="text-xs text-slate-500">No messages yet.</p>
            ) : (
              <div className="space-y-2.5">
                {commentsQuery.data?.results.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
                  >
                    <p className="font-semibold text-slate-800">{c.author_email}</p>
                    <p className="mt-1 text-slate-700">{c.body}</p>
                  </div>
                ))}
              </div>
            )}

            {commentError ? <p className="text-xs text-rose-600">{commentError}</p> : null}

            <form onSubmit={handleCommentSubmit} className="space-y-2 border-t border-slate-200 pt-4">
              <textarea
                rows={3}
                required
                value={commentBody}
                onChange={(e) => setCommentBody(e.target.value)}
                placeholder="Write a message to your CA engagement team..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <Button type="submit" size="sm" disabled={commentMutation.isPending}>
                Send Message
              </Button>
            </form>
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
