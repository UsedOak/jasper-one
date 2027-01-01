from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from customers.models import Customer
from django.core.management import call_command
from django.utils.timezone import now
from foundation.ledger import verify
from service.models import Record
from service.tests import synthetic

from . import connections, mail_sync
from . import test_connections as fixtures
from .inbox import mail_batch
from .models import InboxItem, InboxStream, MailSchedule
from .provider_contracts import GMAIL_READ_SCOPE


class Scheduled(fixtures.Protected):
    send = fixtures.Connections.send
    start = fixtures.Connections.start

    def setUp(self):
        super().setUp()
        callback = self.start()
        self.tokens = {
            "access_token": self.secret,
            "refresh_token": self.secret,
            "scope": GMAIL_READ_SCOPE,
        }
        self.profile = {"emailAddress": "studio@fixture.test", "historyId": "9"}
        with patch(
            "core.connections.exchange", side_effect=[self.tokens, self.profile]
        ):
            self.send("gmail", "callback", 0, callback)

    def test_cached_grant_and_retry_window(self):
        self.send("gmail", "enable", 3)
        with patch(
            "core.connections.exchange",
            side_effect=[
                {**self.tokens, "expires_in": 3600},
                self.profile,
                fixtures.page(10),
            ],
        ):
            mail_sync.tick()
        MailSchedule.objects.update(due=now())
        with patch(
            "core.connections.exchange",
            side_effect=[self.profile, connections.RetryLater("Throttled", 600)],
        ) as calls:
            mail_sync.tick()
            self.assertEqual(len(calls.call_args_list), 2)
            self.assertEqual(calls.call_args_list[0].args[0], connections.GMAIL)
        self.assertGreater(MailSchedule.objects.get().due, now() + timedelta(minutes=9))
        self.assertEqual(InboxStream.objects.get().checkpoint, "10")

    def test_disabled_pause_and_resume(self):
        call_command("process_workflows")
        self.transport.assert_not_called()
        self.send("gmail", "enable", 3)
        self.send("gmail", "pause", 3, status=409)
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.tokens,
                self.profile,
                fixtures.page(11, "a"),
                fixtures.metadata("a"),
                fixtures.message("a"),
            ],
        ):
            call_command("process_workflows")
        self.assertEqual(InboxStream.objects.get().checkpoint, "11")
        self.assertEqual(
            InboxItem.objects.get().inboxchange_set.get().action, "scheduled"
        )
        job = MailSchedule.objects.get()
        self.assertEqual(job.imported, 1)
        self.assertEqual(job.problem, "")
        self.assertIsNotNone(job.checked)
        self.send("gmail", "pause", 4)
        MailSchedule.objects.update(due=now())
        mail_sync.tick()
        self.transport.assert_not_called()
        self.send("gmail", "enable", 5)
        self.send("gmail", "disconnect", 6)
        self.assertFalse(MailSchedule.objects.get().enabled)
        self.assertGreater(verify()[0], 0)

    def test_retries_lease_and_cursor(self):
        self.send("gmail", "enable", 3)
        self.assertIsNotNone(mail_sync.claim())
        self.assertIsNone(mail_sync.claim())
        with patch(
            "core.connections.exchange",
            side_effect=connections.RetryLater("Temporary failure"),
        ) as mock:
            for enabled in (True, False):
                MailSchedule.objects.update(due=now() - timedelta(minutes=1))
                mail_sync.tick()
                self.assertEqual(MailSchedule.objects.get().enabled, enabled)
                mail_sync.tick()
            self.assertEqual(mock.call_count, 2)
        self.assertEqual(InboxStream.objects.get().checkpoint, "9")
        self.send("gmail", "enable", 4)
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.tokens,
                self.profile,
                connections.Missing("Expired history"),
            ],
        ):
            mail_sync.tick()
        self.assertFalse(MailSchedule.objects.get().enabled)
        self.assertEqual(InboxStream.objects.get().checkpoint, "9")

    def test_admin_pause_during_fetch(self):
        self.send("gmail", "enable", 3)

        def fetch(*args):
            self.send("gmail", "pause", 4)
            return [fixtures.page(10, "a")], {"a": fixtures.message("a")}

        with (
            patch("core.connections.exchange", side_effect=[self.tokens, self.profile]),
            patch("core.connections.additions", side_effect=fetch),
        ):
            mail_sync.tick()
        self.assertFalse(InboxItem.objects.exists())
        self.assertEqual(InboxStream.objects.get().checkpoint, "9")

    def test_partial_page_and_missing(self):
        self.send("gmail", "enable", 3)
        page = {**fixtures.page(10, "a"), "historyId": "99", "nextPageToken": "next"}
        with patch(
            "core.connections.exchange",
            side_effect=[self.tokens, self.profile, page, connections.Missing("Gone")],
        ):
            mail_sync.tick()
        self.assertEqual(InboxStream.objects.get().checkpoint, "10")
        self.assertEqual(InboxItem.objects.get().kind, "Exception")

    def test_scheduler_keeps_replies_in_confirmed_customer_history(self):
        self.send("gmail", "enable", 3)
        customer = Customer.objects.create(
            name="Studio", email="studio@fixture.test", kind="Business", status="Client"
        )
        stream = InboxStream.objects.get(provider="gmail")
        mail_batch(
            stream,
            self.owner,
            "9",
            [fixtures.page(10, "a")],
            {"a": fixtures.message("a")},
        )
        first = InboxItem.objects.get(kind="Mail")
        response = self.client.post(
            "/api/inbox",
            {
                "action": "link",
                "customer": str(customer.pk),
                "id": str(first.pk),
                "reason": "Confirmed synthetic conversation",
                "version": 1,
            },
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, 200)
        incoming = dict(fixtures.message("b"), labelIds=["INBOX"])
        sent = dict(
            fixtures.message("c", b"To: studio@fixture.test\nSubject: Reply\n\nSent"),
            labelIds=["SENT"],
        )
        for end in (11, 12):
            MailSchedule.objects.update(due=now())
            with (
                patch(
                    "core.connections.exchange", side_effect=[self.tokens, self.profile]
                ),
                patch(
                    "core.connections.additions",
                    return_value=(
                        [fixtures.page(end, "b", "c")],
                        {"b": incoming, "c": sent},
                    ),
                ),
            ):
                call_command("process_workflows")
        stream.refresh_from_db()
        self.assertEqual(stream.checkpoint, "12")
        self.assertEqual(
            InboxItem.objects.filter(customer=customer, kind="Mail").count(), 3
        )
        self.assertFalse(Record.objects.exists())
        verify()

    def test_automatic_mail_has_no_authority(self):
        rules = {"DocuSeal": "sign@fixture.test", "Inkvoice": "bill@fixture.test"}
        self.send("gmail", "senders", 3, {"DocuSeal": "broken", "Inkvoice": ""}, 400)
        self.send("gmail", "enable", 3)
        messages = [
            fixtures.message(
                mid,
                f"From: {address}\nSubject: Completed\nAuto-Submitted: auto-generated\n\nSynthetic".encode(),
            )
            for mid, address in zip(["a", "b"], rules.values(), strict=True)
        ]
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.tokens,
                self.profile,
                fixtures.page(10, "a", "b"),
                fixtures.metadata("a"),
                messages[0],
                fixtures.metadata("b"),
                messages[1],
            ],
        ):
            mail_sync.tick()
        rows = self.client.get("/api/inbox", secure=True).json()["items"]
        self.assertEqual([row["status"] for row in rows], ["Unmatched"] * 2)
        self.assertFalse(Record.objects.exists())
        self.assertFalse(Customer.objects.exists())


class Threads(fixtures.Protected):
    def test_read_message_only_in_business_conversation(self):
        from django.contrib.auth.models import User
        from core.models import Account
        stream = InboxStream.objects.create(provider="gmail", account=uuid4())
        mail_batch(stream, self.owner, "0", [fixtures.page(1, "a")], {"a": fixtures.message("a")})
        item = InboxItem.objects.get()
        query = {"group": "open", "thread": str(item.pk)}
        def read(**params):
            response = self.client.get("/api/inbox", params, secure=True)
            self.assertEqual(response["Cache-Control"], "no-store")
            return response.json()["items"][0]
        self.assertNotIn("messageText", read(group="open"))
        self.assertNotIn("messageText", read(group="open", message=str(item.pk)))
        self.assertEqual(read(**query)["messageText"], "Private body")
        user = User.objects.create_user("viewer")
        Account.objects.create(user=user, display="Test")
        self.client.force_login(user)
        self.assertEqual(read(**query)["messageText"], "Private body")
        customer = Customer.objects.create(name="Studio", kind="Business", status="Client")
        result = self.client.post("/api/inbox", {
            "action": "link", "id": str(item.pk), "version": item.version,
            "reason": "Confirmed sender", "customer": str(customer.pk),
        }, content_type="application/json", secure=True)
        self.assertEqual(result.status_code, 200)
        row = read(group="linked", thread=str(item.pk))
        self.assertEqual(row["messageText"], "Private body")
        user.is_active = False
        user.save()
        self.assertEqual(self.client.get("/api/inbox", query, secure=True).status_code, 403)

    def test_new_billing_contact_and_notice(self):
        from customers.models import Contact, Person
        from notifications.models import Notification
        from notifications.center import source_state
        stream = InboxStream.objects.create(provider="gmail", account=uuid4())
        c = Customer.objects.create(name="Studio", kind="Business", status="Client")
        person = Person.objects.create(name="Operator", email="Studio@fixture.test")
        contact = Contact.objects.create(customer=c, person=person, billing=True)

        def deliver(n, flags=("INBOX",), raw=None):
            mid = str(n)
            msg = fixtures.message(mid, raw) if raw else fixtures.message(mid)
            msg.update(labelIds=list(flags), threadId=mid)
            mail_batch(stream,self.owner,str(n-1),[fixtures.page(n,mid)],{mid:msg})
            return InboxItem.objects.latest("created")

        item = deliver(1)
        self.assertEqual(item.customer_id,c.pk)
        notice = Notification.objects.get(source_id=item.pk)
        self.assertIn(str(item.pk),source_state(notice)["nextAction"]["url"])
        self.assertNotIn("studio",notice.subject.lower())
        self.assertEqual(notice.push_gate, "Account push disabled")
        from notifications.preferences import push_gate
        prefs = {"push_enabled": True}
        notice.account.notifications = prefs
        self.assertEqual(push_gate(notice.account, notice.kind, notice.priority), "Category filtered")
        prefs["categories"] = {"correspondence": True}
        self.assertEqual(push_gate(notice.account, notice.kind, notice.priority), "Eligible")
        self.assertIsNone(deliver(2,["SPAM","INBOX"]).customer_id)
        self.assertIsNone(deliver(3,["SENT"]).customer_id)
        self.assertIsNone(deliver(4,raw=b"From: studio@fixture.test\nAuto-Submitted: auto-generated\n\n").customer_id)
        self.assertEqual(Notification.objects.filter(kind="correspondence").count(),1)
        contact.archived=True
        contact.save()
        self.assertIsNone(deliver(5).customer_id)
        contact.archived=False
        contact.save()
        other=Customer.objects.create(name="Another",kind="Business",status="Client")
        Contact.objects.create(customer=other,person=person)
        self.assertIsNone(deliver(6).customer_id)
        c.status="Do Not Engage"
        c.save()
        self.assertEqual(source_state(notice)["resolution"],"restricted")
        from notifications.center import restrict_customer
        restrict_customer(c, self.owner)
        notice.refresh_from_db()
        self.assertEqual(notice.resolution, "restricted")
        verify()

    def test_review_inquiry_once(self):
        from customers.models import Opportunity
        from notifications.models import Notification
        from notifications.center import source_state
        stream=InboxStream.objects.create(provider="gmail",account=uuid4())
        c=Customer.objects.create(name="Studio",kind="Business",status="Client")
        from core.test_accounts import operator
        worker = operator()
        self.client.force_login(worker)
        msg=fixtures.message("a",b"To: studio@fixture.test\nSubject: [GENERAL INQUIRY] - Example\n\nPrivate")
        msg["labelIds"]=["SENT","INBOX"]
        for n in (1,2):
            mail_batch(stream,self.owner,str(n-1),[fixtures.page(n,"a")],{"a":msg})
        item=InboxItem.objects.get()
        self.assertIsNone(item.customer_id)
        self.assertFalse(Opportunity.objects.exists())
        notice=Notification.objects.get(source_id=item.pk, account=worker.account)
        self.assertFalse(source_state(notice)["resolution"])
        payload=dict(action="opportunity",id=str(item.pk),version=1,customer=str(c.pk),reason="Checked",name="Website inquiry")
        def post(d):
            return self.client.post("/api/inbox",d,content_type="application/json",secure=True)
        self.assertEqual(post(dict(payload,name=" ")).status_code,400)
        self.assertEqual(post(dict(payload,reason="")).status_code,400)
        c.status="Do Not Engage"
        c.save()
        self.assertEqual(post(payload).status_code,403)
        c.status="Client"
        c.save()
        result=post(payload)
        self.assertEqual(result.status_code,200)
        self.assertEqual(post(payload).status_code,409)
        item.refresh_from_db()
        deal=Opportunity.objects.get()
        self.assertEqual((deal.customer,deal.stage,item.opportunity,item.customer),(c,"New Inquiry",deal,c))
        self.assertEqual(result.json()["opportunity"],str(deal.pk))
        self.assertNotIn("Private",str(result.json()))
        self.assertTrue(source_state(notice)["resolution"])
        verify()

    def test_conversation_text(self):
        from .correspondence import message_text
        from email.message import EmailMessage
        mail = EmailMessage()
        mail.set_content("<style>private</style><p>General &amp; sales</p><script>secret</script>"
                         "<div>Details<img src='https://example.test/track'></div>", subtype="html")
        mail.add_attachment("Attached content", filename="notes.txt")
        self.assertEqual(message_text(mail.as_bytes()), "General & sales\nDetails")
        self.assertEqual(message_text(b"Content-Disposition: attachment; filename=a.txt\n\nHidden"), "")
        self.assertEqual(message_text(b"Subject: Empty\n\n"), "")
        self.assertLess(len(message_text(b"Subject: Long\n\n" + b"a"*90000)), 64100)

    def test_conversation_and_restrictions(self):
        stream = InboxStream.objects.create(provider="gmail", account=uuid4())
        customer = Customer.objects.create(
            name="Studio", email="studio@fixture.test", kind="Business", status="Client"
        )

        def deliver(n, raw=None, flags=None):
            mid = str(n)
            message = fixtures.message(mid, raw) if raw else fixtures.message(mid)
            message["labelIds"] = flags or ["INBOX"]
            mail_batch(
                stream, self.owner, str(n - 1), [fixtures.page(n, mid)], {mid: message}
            )
            return InboxItem.objects.latest("created")

        first = deliver(1)
        self.assertIsNone(first.customer_id)
        response = self.client.post(
            "/api/inbox",
            {
                "action": "link",
                "customer": str(customer.pk),
                "reason": "Operator confirmed",
                "version": 1,
                "id": str(first.pk),
            },
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(deliver(2).customer_id, customer.pk)
        self.assertEqual(
            deliver(
                3, b"To: studio@fixture.test\nSubject: Reply\n\nSent", ["SENT"]
            ).customer_id,
            customer.pk,
        )
        self.assertIsNone(deliver(4, b"From: other@fixture.test\n\nOther").customer_id)
        self.assertEqual(deliver(5, flags=["SPAM"]).status, "Suppressed")
        self.assertIsNone(deliver(6, synthetic(uuid4())).customer_id)
        self.assertFalse(Record.objects.exists())
        rows = self.client.get(
            "/api/inbox",
            {"group": "linked", "customer": customer.pk, "thread": first.pk},
            secure=True,
        ).json()["items"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["direction"], "Sent")
        self.assertEqual([r["messageText"] for r in rows], ["Sent", "Private body", "Private body"])
        customer.status = "Do Not Engage"
        customer.save()
        self.assertIsNone(deliver(7).customer_id)
        customer.status = "Client"
        customer.save()
        Customer.objects.create(
            name="Duplicate", email=customer.email, kind="Business", status="Client"
        )
        self.assertIsNone(deliver(8).customer_id)

    def test_catchup_and_bad_messages(self):
        stream = InboxStream.objects.create(provider="gmail", account=uuid4())

        def read(host, path, headers):
            if "history?" in path:
                start = int(path.split("startHistoryId=")[1].split("&")[0])
                return {
                    "historyId": "12",
                    "history": [
                        fixtures.page(n, str(n))["history"][0]
                        for n in range(start + 1, 13)
                    ],
                }
            key = path.split("/")[-1].split("?")[0]
            if "fields=id,threadId,labelIds,sizeEstimate" in path:
                return {
                    **fixtures.metadata(key),
                    "sizeEstimate": 2**21 if key == "2" else 90000,
                }
            if key == "3":
                return {"id": key, "raw": "%"}
            return fixtures.message(
                key, b"From: test@fixture.test\nSubject: Synthetic\n\n" + b"x" * 80000
            )

        with patch("core.connections.exchange", side_effect=read):
            for start, end in (("0", "10"), ("10", "12")):
                pages, messages = connections.additions({}, start)
                mail_batch(stream, self.owner, start, pages, messages)
                stream.refresh_from_db()
                self.assertEqual(stream.checkpoint, end)
        self.assertEqual(
            InboxItem.objects.filter(kind="Exception", status="Review").count(), 2
        )
        self.assertEqual(InboxItem.objects.filter(kind="Mail").count(), 10)
        self.assertFalse(Customer.objects.exists())
