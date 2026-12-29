"""Tests for maker-checker task transitions, notifications dispatch, comments, and IDOR isolation."""
import pytest
from django.core import mail
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.audit.models import AuditLog
from apps.clients.models import ClientContact, ClientOrganization, EntityType, StaffClientAssignment
from apps.notifications.models import Notification, NotificationChannel, NotificationStatus
from apps.tasks.models import ExternalTaskStatus, Task, TaskComment, TaskStatus


@pytest.mark.django_db
def test_maker_checker_state_machine_audit_and_notifications(
    django_capture_on_commit_callbacks,
) -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    manager = User.objects.create_user(
        email="mgr@firm.in", password="Password123!", full_name="Manager", role=UserRole.MANAGER
    )
    article = User.objects.create_user(
        email="article@firm.in",
        password="Password123!",
        full_name="Article",
        role=UserRole.ARTICLE_ASSISTANT,
    )
    org = ClientOrganization.objects.create(name="Alpha Co", entity_type=EntityType.PVT_LTD)
    StaffClientAssignment.objects.create(client_org=org, staff_user=manager)
    StaffClientAssignment.objects.create(client_org=org, staff_user=article)

    api = APIClient()
    api.force_authenticate(user=manager)

    # Create task assigned to article, reviewed by manager -> queues IN_APP + EMAIL notifications
    with django_capture_on_commit_callbacks(execute=True):
        create_resp = api.post(
            reverse("tasks:task-list"),
            {
                "client_org_id": str(org.id),
                "title": "Prepare GSTR-3B Working",
                "assignee_id": str(article.id),
                "reviewer_id": str(manager.id),
            },
            format="json",
        )
    assert create_resp.status_code == 201
    task_id = create_resp.data["id"]
    assert create_resp.data["status"] == TaskStatus.NOT_STARTED
    assert create_resp.data["external_status"] == ExternalTaskStatus.DOCUMENTS_PENDING
    assert Notification.objects.filter(
        recipient=article, template_key="TASK_ASSIGNED", status=NotificationStatus.SENT
    ).count() == 2
    assert len(mail.outbox) == 1

    # Article moves task NOT_STARTED -> IN_PROGRESS -> UNDER_REVIEW
    api.force_authenticate(user=article)
    assert api.post(
        reverse("tasks:task-transition", args=[task_id]),
        {"status": TaskStatus.IN_PROGRESS},
        format="json",
    ).status_code == 200

    # Invalid jump IN_PROGRESS -> APPROVED rejected (409)
    assert api.post(
        reverse("tasks:task-transition", args=[task_id]),
        {"status": TaskStatus.APPROVED},
        format="json",
    ).status_code == 409

    with django_capture_on_commit_callbacks(execute=True):
        review_resp = api.post(
            reverse("tasks:task-transition", args=[task_id]),
            {"status": TaskStatus.UNDER_REVIEW},
            format="json",
        )
    assert review_resp.status_code == 200
    assert review_resp.data["external_status"] == ExternalTaskStatus.IN_PROGRESS
    assert Notification.objects.filter(
        recipient=manager, template_key="TASK_SUBMITTED_FOR_REVIEW", status=NotificationStatus.SENT
    ).count() == 2

    # Article Assistant CANNOT approve or request changes (403 MAKER_CHECKER_FORBIDDEN)
    for forbidden_state in (TaskStatus.APPROVED, TaskStatus.CHANGES_REQUESTED):
        bad_resp = api.post(
            reverse("tasks:task-transition", args=[task_id]),
            {"status": forbidden_state},
            format="json",
        )
        assert bad_resp.status_code == 403
        assert bad_resp.data["code"] == "MAKER_CHECKER_FORBIDDEN"

    # Manager requests changes -> Article fixes -> resubmits -> Partner approves -> Completed
    api.force_authenticate(user=manager)
    assert api.post(
        reverse("tasks:task-transition", args=[task_id]),
        {"status": TaskStatus.CHANGES_REQUESTED, "comment": "Verify RCM invoice"},
        format="json",
    ).status_code == 200

    api.force_authenticate(user=article)
    assert api.post(
        reverse("tasks:task-transition", args=[task_id]),
        {"status": TaskStatus.UNDER_REVIEW},
        format="json",
    ).status_code == 200

    api.force_authenticate(user=partner)
    with django_capture_on_commit_callbacks(execute=True):
        approve_resp = api.post(
            reverse("tasks:task-transition", args=[task_id]),
            {"status": TaskStatus.APPROVED},
            format="json",
        )
    assert approve_resp.status_code == 200
    assert approve_resp.data["approver"] == partner.id
    assert AuditLog.objects.filter(action="TASK_APPROVED", target_id=task_id).exists()
    assert Notification.objects.filter(
        recipient=article, template_key="TASK_APPROVED", channel=NotificationChannel.EMAIL, status=NotificationStatus.SENT
    ).exists()

    complete_resp = api.post(
        reverse("tasks:task-transition", args=[task_id]),
        {"status": TaskStatus.COMPLETED},
        format="json",
    )
    assert complete_resp.status_code == 200
    assert complete_resp.data["external_status"] == ExternalTaskStatus.COMPLETED


@pytest.mark.django_db
def test_tasks_and_notifications_idor_and_client_comment_isolation() -> None:
    partner = User.objects.create_user(
        email="partner@firm.in", password="Password123!", full_name="Partner", role=UserRole.PARTNER
    )
    client_a = User.objects.create_user(
        email="a@clienta.in", password="Password123!", full_name="Client A", role=UserRole.CLIENT_ADMIN
    )
    client_b = User.objects.create_user(
        email="b@clientb.in", password="Password123!", full_name="Client B", role=UserRole.CLIENT_ADMIN
    )

    org_a = ClientOrganization.objects.create(name="Org A", entity_type=EntityType.PVT_LTD)
    org_b = ClientOrganization.objects.create(name="Org B", entity_type=EntityType.PVT_LTD)
    ClientContact.objects.create(
        client_org=org_a, user=client_a, full_name="A", email="a@clienta.in", is_primary=True
    )
    ClientContact.objects.create(
        client_org=org_b, user=client_b, full_name="B", email="b@clientb.in", is_primary=True
    )

    task_a = Task.objects.create(client_org=org_a, title="Task A")
    task_b = Task.objects.create(client_org=org_b, title="Task B")
    TaskComment.objects.create(task=task_a, author=partner, body="Internal note", is_internal=True)
    TaskComment.objects.create(task=task_a, author=partner, body="Please upload bank statement", is_internal=False)

    notif_b = Notification.objects.create(
        recipient=client_b,
        channel=NotificationChannel.IN_APP,
        template_key="TASK_ASSIGNED",
        title="Secret B",
        body="Secret",
    )

    api = APIClient()
    api.force_authenticate(user=client_a)

    # Client A sees only task_a with external_status (no internal status)
    list_resp = api.get(reverse("tasks:task-list"))
    assert list_resp.status_code == 200
    assert [t["id"] for t in list_resp.data["results"]] == [str(task_a.id)]
    assert "external_status" in list_resp.data["results"][0]
    assert "status" not in list_resp.data["results"][0]

    # Client A gets 404 on Client B's task, comments, and time logs
    assert api.get(reverse("tasks:task-detail", args=[task_b.id])).status_code == 404
    assert api.get(reverse("tasks:task-comments", args=[task_b.id])).status_code == 404

    # Client A sees only external comments on task_a and cannot post internal comments
    comments_resp = api.get(reverse("tasks:task-comments", args=[task_a.id]))
    assert comments_resp.status_code == 200
    assert comments_resp.data["count"] == 1
    assert comments_resp.data["results"][0]["body"] == "Please upload bank statement"

    assert api.post(
        reverse("tasks:task-comments", args=[task_a.id]),
        {"body": "Hack", "is_internal": True},
        format="json",
    ).status_code == 403

    # Client A cannot transition tasks or view time logs
    assert api.post(
        reverse("tasks:task-transition", args=[task_a.id]),
        {"status": TaskStatus.IN_PROGRESS},
        format="json",
    ).status_code == 403
    assert api.get(reverse("tasks:task-time-logs", args=[task_a.id])).status_code == 403

    # Client A gets 404 on Client B's notification
    assert api.post(reverse("notifications:notification-mark-read", args=[notif_b.id])).status_code == 404
