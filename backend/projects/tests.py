import io, zipfile
from uuid import uuid4
from unittest.mock import patch, Mock
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from customers.models import Customer, Opportunity, Location
from equipment.models import Asset, Backup
from files.models import Node, Revision, Blob, Link
from foundation.ledger import verify
from foundation.models import Business
from foundation.search import results
from foundation.overview import dashboard
from .models import Project, Website
from .checks_https import test_site as probe, domain, resolve


class Projects(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("operator")
        self.client.force_login(self.user)
        self.c = Customer.objects.create(
            name="Iris", status="Prospect", kind="Business"
        )
        self.other = Customer.objects.create(
            name="Other", status="Client", kind="Business"
        )
        self.base = dict(
            customer=str(self.c.pk),
            name="Lab deployment",
            kind="Infrastructure",
            status="Planning",
        )
        self.site = dict(
            self.base,
            kind="Website",
            domain="example.org",
            platform="Static",
            siteName="Orchid",
            subdomain="orchid",
        )

    def post(self, data, code=200, path="projects"):
        r = self.client.post(
            "/api/" + path, data, secure=True, content_type="application/json"
        )
        self.assertEqual(r.status_code, code, getattr(r, "data", None))
        return r.json() if code == 200 and not r.streaming else r

    def test_recorded_maintenance(self):
        from datetime import date
        from .maintenance import summary,resolve
        sites=[Website.objects.create(customer=self.c,name=str(i),domain=f"m{i}.example.org",platform="Static")
               for i in range(3)]
        today=date(2028,2,29)
        self.assertEqual(summary(self.c,today)["unverified"],3)
        def change(site,end):
            return dict(action="maintenance",id=str(site.pk),siteVersion=1,intent=str(uuid4()),
                        status="Covered" if end else "No",through=end,source="Shared terms")
        first=change(sites[0],"2028-02-29")
        self.post(dict(first,through=""),400)
        self.post(first)
        self.post(first)
        self.post(dict(first,intent=str(uuid4())),409)
        self.post(change(sites[1],"2028-04-03"))
        self.post(change(sites[2],""))
        self.assertEqual(summary(self.c,today)["covered"],2)
        self.assertEqual(summary(self.c,today)["next"],today)
        self.assertEqual(summary(self.c,date(2028,3,1))["expired"],1)
        self.assertTrue(resolve(sites[0].siteevent_set.get().snapshot,today)["soon"])
        Website.objects.filter(pk=sites[0].pk).update(customer=self.other)
        self.assertEqual(summary(self.other,today)["one"]["status"],"Unverified")
        self.assertEqual(self.post({"action":"websites","customer":str(self.c.pk)})["count"],2)

    def test_personal_resume_and_checklist(self):
        p = self.post(dict(self.base, action="create", checklist=[dict(name="Review",done=False)]))
        url = "/api/search/library?resume=project"
        self.assertIsNone(self.client.get(url, secure=True).json()["project"])
        self.post(dict(action="recent", category="Projects", id=p["id"]), path="search/library")
        command = dict(action="checklist", version=p["version"], id=p["id"], done=[True])
        self.post(dict(command, name="Unexpected"), 400)
        self.post(dict(command, done=[1]), 400)
        result = self.post(command)
        self.assertEqual(result["status"], "Planning")
        self.post(command, 409)
        self.assertEqual(self.client.get(url, secure=True).json()["project"]["done"], 1)
        card = next(row for row in dashboard()["projects"]["active"] if str(row["id"]) == p["id"])
        self.assertEqual((card["total"], card["done"], card["next"]), (1, 1, None))
        self.assertNotIn("details__checklist", card)
        self.c.status = "Do Not Engage"
        self.c.save(update_fields=["status"])
        self.assertIsNone(self.client.get(url, secure=True).json()["project"])
        card = next(row for row in dashboard()["projects"]["active"] if str(row["id"]) == p["id"])
        self.assertTrue(card["restricted"])
        self.assertIsNone(card["total"])
        self.c.status = "Prospect"
        self.c.save(update_fields=["status"])
        self.post(dict(action="clear_recent"), path="search/library")
        self.assertIsNone(self.client.get(url, secure=True).json()["project"])

    def test_flow(self):
        o = Opportunity.objects.create(customer=self.c, name="Lab", stage="Accepted")
        d = dict(
            self.base,
            action="create",
            origin=str(o.id),
            milestones=[dict(name="Review", expected="2020-01-02")],
        )
        self.post(d, 400)
        self.post(dict(d, confirmed=True, customer=str(self.other.id)), 404)
        p = self.post(dict(d, confirmed=True))
        self.assertEqual(dashboard()["projects"]["late"], 1)
        self.assertEqual(results(p["code"])[0]["items"][0]["id"], p["id"])
        o.refresh_from_db()
        self.c.refresh_from_db()
        self.assertEqual((o.stage, self.c.status), ("Accepted", "Prospect"))
        loc = Location.objects.create(customer=self.other, name="Remote")
        self.post(
            dict(
                self.base,
                id=p["id"],
                action="edit",
                checklist=[],
                milestones=[],
                network=[],
                version=1,
                location=str(loc.pk),
            ),
            404,
        )
        self.post(
            dict(
                self.base,
                id=p["id"],
                action="edit",
                version=1,
                checklist=[],
                milestones=[],
                network=[dict(vlan="4095")],
            ),
            400,
        )
        a = Asset.objects.create(customer=self.other, name="Router")
        link = dict(action="asset", asset=str(a.id), version=1, id=p["id"])
        self.post(link, 404)
        a.customer = self.c
        a.save()
        self.post(link)
        self.post(link, 409)
        self.post(dict(action="archive", reason="Finished", version=2, id=p["id"]))
        self.post(dict(link, version=3), 403)
        self.assertEqual(self.post(dict(action="list"))["count"], 0)
        self.assertEqual(self.post(dict(action="list", all=True))["count"], 1)
        self.assertIsNone(Asset.objects.get().retired)
        self.assertEqual(verify()[0], 3)
        self.assertEqual(Business.objects.count(), 3)

    def test_restrictions(self):
        for status in ("Archived", "Do Not Engage"):
            self.c.status = status
            self.c.save()
            self.post(dict(self.base, action="create"), 403)
        self.client.logout()
        self.post(dict(action="list"), 403)

    def test_sites(self):
        p = self.post(dict(self.site, action="create"))
        self.post(dict(self.base, kind="Website", action="create", site=p["site"]))
        self.assertEqual(Website.objects.count(), 1)
        self.assertEqual(self.post({"action": "websites"})["count"], 1)
        self.assertEqual(
            self.post(
                {"field": "platform", "component": "Website", "q": "St"}, path="suggest"
            ),
            ["Static"],
        )
        self.assertTrue(results("Orchid", "Websites"))
        d = dict(id=p["id"], version=1)
        self.post(dict(d, action="test"), 400)
        with patch(
            "projects.api.test_site",
            return_value={"domain": "example.org", "status": 200},
        ):
            r = self.post(
                dict(
                    d,
                    action="test",
                    authorized=True,
                    siteVersion=1,
                    domain="example.org",
                )
            )
            self.assertEqual(r["website"]["result"]["status"], 200)
        with patch("socket.socket", side_effect=AssertionError):
            for i, action in enumerate(["publish", "remove"], 2):
                r = self.post(dict(id=p["id"], version=i, action=action))
                self.assertIn("Blocked", r["preview"]["state"])
        wp = self.post(
            dict(
                self.site,
                domain="example.net",
                wordpress=True,
                subdomain="",
                action="create",
            )
        )
        self.post(dict(id=wp["id"], version=1, action="publish"), 400)
        self.post(
            dict(
                self.base,
                id=wp["id"],
                version=1,
                siteVersion=1,
                checklist=[],
                milestones=[],
                action="edit",
                handoff="2026-01-01",
            ),
            400,
        )

    def test_redesign_partial_edit_preserves_terms_and_rejects_stale_site(self):
        original = self.post(dict(self.site, action="create", metadata={
            "registrar": "Registrar", "domainRenewal": "2028-01-15",
        }))
        redesign = self.post(dict(self.base, kind="Website", action="create",
                                  site=original["site"]))
        site = Website.objects.get()
        site.result = {"domain": site.domain, "status": 200}
        site.save()
        edit = dict(self.site, action="website", id=redesign["id"], version=1,
                    siteVersion=1, domain="New.Example.org", metadata={"hosting": "Host"})
        with patch("projects.api.test_site") as probe:
            updated = self.post(edit)["website"]
            probe.assert_not_called()
        self.assertEqual(updated["result"], {})
        self.assertEqual(updated["domain"], "new.example.org")
        self.assertEqual(updated["metadata"]["domainRenewal"], "2028-01-15")
        self.assertEqual(updated["metadata"]["registrar"], "Registrar")
        self.post(dict(edit, id=original["id"]), 409)
        site.refresh_from_db()
        self.assertEqual(site.version, 2)
        self.assertEqual(site.project_set.count(), 2)

    def test_status_vocabulary(self):
        from .checks_https import category
        for name, codes in {"responding":[204],"redirect":[301,307],"response":[304],
            "restricted":[401,403],"missing":[404,410],"unsupported":[405,501],
            "limited":[429],"server":[500,503]}.items():
            for code in codes:
                self.assertEqual(category({"status":code}),name)

    def test_reachability_is_scoped_and_transient(self):
        site = self.post(dict(self.site, action="registerSite", intent=str(uuid4()), aliases=[],
                              lifecycle="Live", domain="public-site.org"))
        data = dict(action="reachability", id=site["id"], domain=site["domain"], version=site["version"])
        with patch("projects.api.test_site", return_value={"status": 204, "tls": "private"}) as probe:
            self.post(dict(data, domain="different.org"), 400)
            result = self.post(data)
            self.assertEqual(result["status"],204)
            self.assertNotIn("tls",result)
            self.assertTrue(self.post(dict(data,refresh=True))["cached"])
            from .models import ForegroundCheck
            from datetime import timedelta
            from django.utils.timezone import now
            ForegroundCheck.objects.update(checked=now()-timedelta(seconds=59))
            self.assertTrue(self.post(data)["cached"])
            probe.assert_called_once_with("public-site.org")
            ForegroundCheck.objects.update(checked=now()-timedelta(seconds=61))
            self.assertFalse(self.post(data)["cached"])
            self.c.status = "Do Not Engage"
            self.c.save()
            self.post(data, 403)
            self.assertEqual(probe.call_count, 2)
        self.assertEqual(Website.objects.get(pk=site["id"]).version, site["version"])

    def test_standalone_registration_and_alias_history(self):
        data = dict(self.site, action="registerSite", intent=str(uuid4()), aliases=["WWW.Example.org"],
                    lifecycle="Live", platformType="WordPress")
        with patch("projects.api.test_site") as probe:
            site = self.post(data)
            probe.assert_not_called()
        self.assertEqual(self.post(data)["id"], site["id"])
        self.post(dict(data, siteName="Changed"), 409)
        self.assertFalse(Project.objects.exists())
        self.assertTrue(site["wordpress"])
        self.assertEqual(results("www.example.org", "Websites")[0]["items"][0]["url"],
                         "/websites/" + site["id"])
        self.assertEqual(self.post(dict(action="websites", q="www."))["count"], 1)
        self.post(dict(self.site, action="create", customer=str(self.other.pk),
                       domain="www.example.org"), 409)
        edit = dict(data, action="updateSite", intent=str(uuid4()), id=site["id"], siteVersion=1,
                    aliases=[], domain="new.example.org")
        self.post(edit)
        self.post(dict(edit, intent=str(uuid4())), 409)
        detail = self.post(dict(action="siteDetail", id=site["id"]))
        self.assertEqual(detail["history"][1]["domain"], "example.org")
        self.assertEqual(detail["aliases"], [])
        self.assertEqual(verify()[0], 2)
        self.c.status = "Do Not Engage"
        self.c.save()
        self.post(dict(edit, siteVersion=2, intent=str(uuid4())), 403)
        self.client.logout()
        self.post(dict(action="siteDetail", id=site["id"]), 403)

    def test_network(self):
        for host in [
            "localhost",
            "192.168.0.1",
            "https://example.org",
            "example.org:22",
            "example.org/path",
            "user@example.org",
            "bad.local",
            "Key.example.org",
            ".".join(["a" * 63] * 4 + ["org"]),
        ]:
            with self.assertRaises(ValidationError):
                domain(host)
        for address in [
            "127.0.0.1",
            "10.0.0.1",
            "169.254.169.254",
            "100.64.0.1",
            "224.0.0.1",
        ]:
            with patch(
                "subprocess.run",
                return_value=Mock(stdout="8.8.8.8 STREAM\n" + address + " STREAM"),
            ):
                with self.assertRaises(ValueError):
                    resolve("example.org")
        with (
            patch("projects.checks_https.resolve", return_value="8.8.8.8"),
            patch("socket.socket") as sock,
            patch("ssl.create_default_context") as ctx,
        ):
            tls = ctx.return_value.wrap_socket.return_value.__enter__.return_value
            tls.getpeercert.return_value = {"notAfter": "test"}
            tls.recv.return_value = (
                b"HTTP/1.1 302 Found\r\nLocation: https://localhost/\r\n"
            )
            self.assertEqual(probe("example.org")["status"], 302)
            sock.return_value.__enter__.return_value.connect.assert_called_once_with(
                ("8.8.8.8", 443)
            )
            tls.sendall.assert_called_once()
            import ssl
            from .checks_https import category
            tls.recv.return_value=b"invalid\n"
            self.assertEqual(category(probe("example.org")), "unavailable")
            for error, expected in ((ssl.SSLCertVerificationError,"certificate"),(ssl.SSLError,"tls"),(TimeoutError,"timeout")):
                tls.recv.side_effect=error
                self.assertEqual(category(probe("example.org")), expected)

    def test_reference_website_lifecycle(self):
        from .models import RenewalDecision, ProviderService
        project = self.post(dict(self.site, action="create", scope="Website build USD 400",
                                 metadata={"launch":"2027-02-01"}))
        key = project["site"]
        for category, payer, dates in [
            ("Domain","Customer",dict(renewal="2028-01-15")),
            ("Hosting","Jasper",dict(expires="2028-01-15", cancellation="2028-01-08")),
            ("SSL","Unknown",{}),
        ]:
            data = dict(action="saveTerm", site=key,intent=str(uuid4()),category=category,
                        resource="example.org",payer=payer,renewer=payer,
                        effective="2027-01-15" if dates else "",
                        sites=[dict(id=key,included_through="2028-01-31" if dates else "")],**dates)
            self.post(data)
        self.assertEqual(str(RenewalDecision.objects.earliest("due").due),"2028-01-08")
        self.assertFalse(RenewalDecision.objects.filter(service__category="SSL").exists())
        terms = self.post(dict(action="terms",site=key))["items"]
        hosting = next(t for t in terms if t["category"]=="Hosting")
        self.assertEqual((hosting["gap"],hosting["payer"]),(16,"Jasper"))
        self.post(dict(action="edit",id=project["id"],version=1,siteVersion=1,
                       name="Website",status="Completed",checklist=[],milestones=[]))
        self.post(dict(action="archive",id=project["id"],version=2))
        self.assertEqual(self.post(dict(action="websites"))["items"][0]["id"],key)
        self.assertEqual(RenewalDecision.objects.exclude(state="Resolved").count(),4)
        self.assertEqual(Website.objects.get().lifecycle,"")
        self.post(dict(self.site,action="updateSite",id=key,siteVersion=1,lifecycle="Retired",
                       intent=str(uuid4())),409)
        response = self.post(dict(self.site,action="create",name="Redesign",site=key))
        self.assertEqual(response["site"],key)
        self.assertEqual(ProviderService.objects.count(),3)
        self.assertEqual(Website.objects.count(),1)

    def test_preview_cycle(self):
        from datetime import timedelta
        from PIL import Image
        from django.utils.timezone import now
        from . import previews
        from .models import SitePreview
        data = dict(self.site, action="registerSite", intent=str(uuid4()), lifecycle="Live")
        site = self.post(data)
        key = site["id"]
        self.assertTrue(site["preview"]["pending"])
        self.assertFalse(site["preview"]["photo"])
        output = io.BytesIO()
        Image.new("RGB",(1440,900),"teal").save(output,format="WEBP")
        with patch("projects.previews.render",return_value=output.getvalue()) as render:
            previews.tick()
            previews.tick()
            render.assert_called_once_with(site["domain"])
        row = SitePreview.objects.get()
        self.assertEqual(row.due-row.captured,timedelta(days=30))
        refresh = dict(action="refreshPreview",id=key,siteVersion=1)
        info = self.post(refresh)
        self.assertFalse(info["pending"])
        url = info["photo"]
        self.assertEqual(self.client.get(url,secure=True).content,output.getvalue())
        self.assertEqual(self.post(dict(action="websites"))["items"][0]["photo"],url)
        row.attempted = now()-timedelta(minutes=16)
        row.save()
        self.assertTrue(self.post(refresh)["pending"])
        with patch("projects.previews.render",side_effect=TimeoutError):
            previews.tick()
        failed = self.post(refresh)
        self.assertTrue(failed["failed"])
        self.assertEqual(failed["photo"],url)
        self.assertEqual(failed["captured"],info["captured"])
        self.c.status = "Do Not Engage"
        self.c.save()
        self.post(refresh,403)
        SitePreview.objects.update(due=now())
        with patch("projects.previews.render") as render:
            previews.tick()
            render.assert_not_called()
        self.c.status = "Client"
        self.c.save()
        def supersede(host):
            updated = self.post(dict(data,action="updateSite",domain="new.example.org",id=key,
                                     siteVersion=1,intent=str(uuid4())))
            self.assertFalse(updated["preview"]["photo"])
            return output.getvalue()
        with patch("projects.previews.render",side_effect=supersede):
            previews.tick()
        self.assertIsNone(SitePreview.objects.get().image)
        self.assertEqual(self.client.get(url,secure=True).status_code,404)
        self.client.logout()
        self.assertIn(self.client.get(url,secure=True).status_code,(401,403))
        self.post(refresh,403)

    def test_preview_broker(self):
        from .preview_fetch import destination, Broker
        with self.assertRaises(ValueError):
            destination("https://admin.example.org/", ["admin.example.org"])
        with patch("projects.preview_fetch.resolve",return_value="168.63.129.16"):
            with self.assertRaises(ValueError):
                destination("https://example.com/")
        for url in ("http://example.com","https://localhost","https://127.0.0.1","file:///etc/hosts",
                    "https://[::1]/","https://x:y@example.org/","https://example.org:8080/","https://a.internal"):
            with self.assertRaises((ValueError,ValidationError)):
                destination(url)
        with patch("projects.checks_https.subprocess.run",return_value=Mock(stdout="1.1.1.1 STREAM\n10.0.0.1 STREAM")):
            with self.assertRaises(ValueError):
                destination("https://cdn.example.com/logo.png")
        from unittest.mock import MagicMock
        broker = Broker()
        broker.context = MagicMock()
        with patch("projects.preview_fetch.resolve",return_value="1.1.1.1"), \
             patch("projects.preview_fetch.socket.socket") as sock, \
             patch("projects.preview_fetch.http.client.HTTPResponse") as response:
            redirect = response.return_value.__enter__.return_value
            redirect.status = 302
            redirect.headers = {"Location":"https://169.254.169.254/"}
            with self.assertRaises(ValidationError):
                broker.fetch("https://example.org/")
            sock.return_value.__enter__.return_value.connect.assert_called_once_with(("1.1.1.1",443))
            self.assertEqual(broker.context.wrap_socket.call_args.kwargs["server_hostname"],"example.org")

    def test_standalone_screenshot(self):
        site = self.post(dict(self.site,action="registerSite",intent=str(uuid4())))
        node = Node.objects.create(name="Screenshot",current=1)
        blob = Blob.objects.create(digest="a"*64,size=4,kind="PNG",pages=1)
        Revision.objects.create(node=node,number=1,actor=self.user,blob=blob,original="screen.png")
        data = dict(action="siteMaterial",node=str(node.pk),number=1,role="Screenshot",
                    id=site["id"],siteVersion=1,intent=str(uuid4()))
        self.post(data,404)
        Link.objects.create(node=node,customer=self.c)
        self.assertEqual(self.post(data)["materials"][0]["number"],1)
        self.assertEqual(self.post(data)["version"],2)
        self.assertIn(str(node.pk), self.post(dict(action="websites"))["items"][0]["photo"])
        from .models import SitePreview
        from django.utils.timezone import now
        SitePreview.objects.update(captured=now(), image=b"mock")
        pref = dict(action="previewPreference", id=site["id"], siteVersion=2, manual=True, intent=str(uuid4()))
        self.assertIn(str(node.pk), self.post(pref)["preview"]["photo"])
        self.assertTrue(self.post(pref)["preview"]["manual"])
        self.post(dict(pref,intent=str(uuid4())),409)
        node.state = "trash"
        node.save()
        self.assertIn("/api/projects/preview/", self.post(dict(action="websites"))["items"][0]["photo"])
        SitePreview.objects.update(captured=None,image=None)
        self.assertFalse(self.post(dict(action="websites"))["items"][0]["photo"])

    def test_handover(self):
        p = self.post(dict(self.site, action="create", notes="Private"))
        node = Node.objects.create(name="Logo", current=1)
        blob = Blob.objects.create(digest="a" * 64, size=4, kind="PNG", pages=1)
        Revision.objects.create(
            node=node, number=1, actor=self.user, blob=blob, original="logo.png"
        )
        d = dict(
            id=p["id"],
            version=1,
            action="material",
            role="Document",
            node=str(node.id),
            number=1,
        )
        self.post(d, 404)
        Link.objects.create(node=node, customer=self.c)
        r = self.post(d)
        self.post(
            dict(
                id=p["id"], action="export", version=2, selected=[r["files"][0]["key"]]
            ),
            400,
        )
        r = self.post(dict(d, version=2, role="Deliverable"))
        with patch("files.storage.read", return_value=b"logo"):
            z = self.post(
                dict(
                    action="export",
                    version=3,
                    id=p["id"],
                    selected=[r["files"][0]["key"]],
                )
            )
            archive = zipfile.ZipFile(io.BytesIO(b"".join(z.streaming_content)))
            self.assertEqual(archive.namelist(), ["Deliverables/001-logo.png"])

    def test_protected_configuration(self):
        a = Asset.objects.create(customer=self.c, name="Device")
        b = Backup.objects.create(
            customer=self.c, asset=a, revision=1, actor=self.user, encrypted=b"fixture"
        )
        p = self.post(dict(self.base, action="create"))
        self.post(dict(id=p["id"], action="asset", asset=str(a.pk), version=1))
        d = dict(
            id=str(a.pk), project=p["id"], action="project", version=2, backup=str(b.pk)
        )
        self.post(d, 403, "equipment/vault")
        from django.utils import timezone

        session = self.client.session
        session["vault"] = [str(a.id), timezone.now().timestamp()]
        session.save()
        self.post(d, 200, "equipment/vault")
        self.assertEqual(b.configuration_set.count(), 1)
        self.assertEqual(Backup.objects.count(), 1)

    def test_merge_binding_and_history(self):
        path = "customers/" + str(self.other.pk) + "/merge"
        args = {
            "action": "preview",
            "source": self.c.number,
            "version": self.other.version,
        }

        def confirm():
            preview = self.post(args, path=path)
            return dict(
                args,
                action="confirm",
                confirmed=True,
                token=preview["token"],
                reason="Test merge",
                choices={k: "keep" for k in preview["conflicts"]},
            )

        stale = confirm()
        p = self.post(dict(self.site, action="create"))
        self.post(stale, 409, path)
        self.post(confirm(), 200, path)
        self.assertEqual(Project.objects.get().customer, self.other)
        self.assertEqual(Website.objects.get().customer, self.other)
        self.assertEqual(
            Project.objects.get().event_set.get(action="created").customer, self.c
        )
        self.assertEqual(p["code"], Project.objects.get().code)
        verify()
