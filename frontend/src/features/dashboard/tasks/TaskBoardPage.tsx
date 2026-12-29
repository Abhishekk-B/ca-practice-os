import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckSquare, Columns3, List, Plus } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";

import {
  type BadgeTone,
  Button,
  Card,
  Drawer,
  EmptyState,
  FormField,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/Primitives";
import { TaskDetailDrawer } from "@/features/dashboard/tasks/TaskDetailDrawer";
import { ApiClientError, apiRequest } from "@/lib/api";
import type { ClientOrganization } from "@/types/clients";
import type { PaginatedResponse } from "@/types/common";
import {
  type CreateTaskPayload,
  TASK_PRIORITY_LABELS,
  TASK_STATUS_LABELS,
  type TaskItem,
  type TaskPriority,
  type TaskStatus,
} from "@/types/tasks";

const STATUS_TONES: Record<TaskStatus, BadgeTone> = {
  NOT_STARTED: "neutral",
  IN_PROGRESS: "info",
  UNDER_REVIEW: "warning",
  CHANGES_REQUESTED: "danger",
  APPROVED: "success",
  COMPLETED: "success",
};

const BOARD_COLUMNS: TaskStatus[] = [
  "NOT_STARTED",
  "IN_PROGRESS",
  "UNDER_REVIEW",
  "CHANGES_REQUESTED",
  "APPROVED",
  "COMPLETED",
];

export function TaskBoardPage() {
  const queryClient = useQueryClient();
  const [viewMode, setViewMode] = useState<"board" | "list">("board");
  const [clientFilter, setClientFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState<TaskStatus | "ALL">("ALL");
  const [priorityFilter, setPriorityFilter] = useState<TaskPriority | "ALL">("ALL");
  const [selectedTask, setSelectedTask] = useState<TaskItem | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [newClientId, setNewClientId] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newPriority, setNewPriority] = useState<TaskPriority>("MEDIUM");
  const [newDueDate, setNewDueDate] = useState("");
  const [newAssigneeId, setNewAssigneeId] = useState("");
  const [newReviewerId, setNewReviewerId] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);

  const clientsQuery = useQuery({
    queryKey: ["clients", "for-tasks"],
    queryFn: () => apiRequest<PaginatedResponse<ClientOrganization>>("/clients/?page_size=100"),
  });

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    params.set("page_size", "100");
    if (clientFilter !== "ALL") params.set("client_org", clientFilter);
    if (statusFilter !== "ALL") params.set("status", statusFilter);
    if (priorityFilter !== "ALL") params.set("priority", priorityFilter);
    return `?${params.toString()}`;
  }, [clientFilter, priorityFilter, statusFilter]);

  const tasksQuery = useQuery({
    queryKey: ["tasks", clientFilter, statusFilter, priorityFilter],
    queryFn: () => apiRequest<PaginatedResponse<TaskItem>>(`/tasks/${queryString}`),
  });

  const createMutation = useMutation({
    mutationFn: (payload: CreateTaskPayload) =>
      apiRequest<TaskItem>("/tasks/", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setCreateError(null);
      setNewTitle("");
      setNewDescription("");
      setNewAssigneeId("");
      setNewReviewerId("");
      setCreateOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: (err) => {
      setCreateError(err instanceof ApiClientError ? err.envelope.message : "Failed to create task.");
    },
  });

  const tasks = tasksQuery.data?.results ?? [];
  const clients = clientsQuery.data?.results ?? [];

  const handleCreateSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const targetClientId = newClientId || clients[0]?.id;
    if (!targetClientId) {
      setCreateError("Select a client organization first.");
      return;
    }
    createMutation.mutate({
      client_org_id: targetClientId,
      title: newTitle,
      description: newDescription,
      priority: newPriority,
      due_date: newDueDate || null,
      assignee_id: newAssigneeId.trim() || null,
      reviewer_id: newReviewerId.trim() || null,
    });
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Maker-Checker Task Board</h1>
          <p className="text-sm text-slate-600">
            Preparer → Manager Review → Partner Approval workflow with time tracking and comments.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => setViewMode("board")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
                viewMode === "board" ? "bg-brand-600 text-white" : "text-slate-600"
              }`}
            >
              <Columns3 className="h-3.5 w-3.5" />
              Board
            </button>
            <button
              type="button"
              onClick={() => setViewMode("list")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${
                viewMode === "list" ? "bg-brand-600 text-white" : "text-slate-600"
              }`}
            >
              <List className="h-3.5 w-3.5" />
              List
            </button>
          </div>

          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            New Task
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-3">
          <select
            value={clientFilter}
            onChange={(e) => setClientFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter tasks by client"
          >
            <option value="ALL">All Clients</option>
            {clients.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as TaskStatus | "ALL")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter tasks by status"
          >
            <option value="ALL">All Statuses</option>
            {Object.entries(TASK_STATUS_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>

          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value as TaskPriority | "ALL")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter tasks by priority"
          >
            <option value="ALL">All Priorities</option>
            {Object.entries(TASK_PRIORITY_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </Card>

      {tasksQuery.isLoading ? (
        <Card className="space-y-3 p-6">
          <LoadingSkeleton className="h-12 w-full" />
          <LoadingSkeleton className="h-12 w-full" />
        </Card>
      ) : tasks.length === 0 ? (
        <EmptyState
          icon={<CheckSquare className="h-10 w-10" />}
          title="No tasks found"
          description="Create an engagement task to track preparer execution and reviewer sign-off."
          action={
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              Create Task
            </Button>
          }
        />
      ) : viewMode === "board" ? (
        <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-6">
          {BOARD_COLUMNS.map((colStatus) => {
            const colTasks = tasks.filter((t) => t.status === colStatus);
            return (
              <div
                key={colStatus}
                className="flex flex-col rounded-xl border border-slate-200 bg-slate-100/70 p-3"
              >
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-800">
                    {TASK_STATUS_LABELS[colStatus]}
                  </span>
                  <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600">
                    {colTasks.length}
                  </span>
                </div>

                <div className="space-y-2.5">
                  {colTasks.map((task) => (
                    <button
                      key={task.id}
                      type="button"
                      onClick={() => setSelectedTask(task)}
                      className="w-full rounded-lg border border-slate-200 bg-white p-3 text-left shadow-sm transition-colors hover:border-brand-500"
                    >
                      <p className="text-xs font-semibold text-slate-900">{task.title}</p>
                      <p className="mt-1 truncate text-[11px] text-slate-500">
                        {task.client_org_name}
                      </p>
                      <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                        <span>{task.priority}</span>
                        <span>{task.due_date ?? "No due"}</span>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <Card className="overflow-hidden">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Task</th>
                <th className="px-4 py-3">Client</th>
                <th className="px-4 py-3">Assignee</th>
                <th className="px-4 py-3">Reviewer</th>
                <th className="px-4 py-3">Due Date</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {tasks.map((task) => (
                <tr
                  key={task.id}
                  onClick={() => setSelectedTask(task)}
                  className="cursor-pointer hover:bg-slate-50"
                >
                  <td className="px-4 py-3 font-medium text-slate-900">{task.title}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{task.client_org_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {task.assignee_email ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {task.reviewer_email ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{task.due_date ?? "—"}</td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      label={TASK_STATUS_LABELS[task.status]}
                      tone={STATUS_TONES[task.status]}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* Create Task Drawer */}
      <Drawer
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="New Engagement Task"
        subtitle="Creates a maker-checker task and notifies the assigned preparer."
      >
        {createError ? (
          <div className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{createError}</div>
        ) : null}

        <form onSubmit={handleCreateSubmit} className="space-y-4">
          <FormField label="Client Organization" htmlFor="tsk-client" required>
            <select
              id="tsk-client"
              value={newClientId || clients[0]?.id || ""}
              onChange={(e) => setNewClientId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {clients.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </FormField>

          <FormField label="Task Title" htmlFor="tsk-title" required>
            <input
              id="tsk-title"
              type="text"
              required
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Prepare GSTR-3B Working & ITC Check"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Priority" htmlFor="tsk-priority">
              <select
                id="tsk-priority"
                value={newPriority}
                onChange={(e) => setNewPriority(e.target.value as TaskPriority)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {Object.entries(TASK_PRIORITY_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Due Date" htmlFor="tsk-due">
              <input
                id="tsk-due"
                type="date"
                value={newDueDate}
                onChange={(e) => setNewDueDate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </FormField>
          </div>

          <FormField label="Assignee User UUID (Optional)" htmlFor="tsk-assignee">
            <input
              id="tsk-assignee"
              type="text"
              value={newAssigneeId}
              onChange={(e) => setNewAssigneeId(e.target.value)}
              placeholder="Staff UUID"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
            />
          </FormField>

          <FormField label="Reviewer User UUID (Optional)" htmlFor="tsk-reviewer">
            <input
              id="tsk-reviewer"
              type="text"
              value={newReviewerId}
              onChange={(e) => setNewReviewerId(e.target.value)}
              placeholder="Manager / Partner UUID"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
            />
          </FormField>

          <FormField label="Description" htmlFor="tsk-desc">
            <textarea
              id="tsk-desc"
              rows={3}
              value={newDescription}
              onChange={(e) => setNewDescription(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>

          <div className="flex justify-end gap-3 border-t border-slate-200 pt-4">
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMutation.isPending}>
              {createMutation.isPending ? "Creating..." : "Create Task"}
            </Button>
          </div>
        </form>
      </Drawer>

      <TaskDetailDrawer
        task={selectedTask}
        onClose={() => setSelectedTask(null)}
        onTaskUpdated={(updated) => setSelectedTask(updated)}
      />
    </div>
  );
}
