# Development connections · 0.7.0-dev.13

See [opportunity progress and verified website workflows](../STAGE-7-WORKFLOWS.md) for the dev.13 scheduler and synthetic qualification tests.

For Inkvoice and DocuSeal see [automatic discovery and review](../STAGE-7-LINKS.md). Start discovery separately on each synthetic account after reviewing the Inkvoice quote expiry warning. Enable each provider before creating the fictional records to monitor.

## Inkvoice recovery

In **Admin → Integrations**, **Automatic retry** shows when the scheduler can next check that document type. Temporary connection errors, rate limits and provider outages recover automatically once reads succeed. The wait grows from two minutes to an hour, or longer when requested by Inkvoice. **Stopped** requires review. Check credentials, certificate, account and provider response before choosing **Retry discovery**. Existing stopped scans stay stopped until explicitly resumed. **Pause automatic sync** suspends checks. This policy also covers linked document reads. It never resubmits a customer change.

## First connection

For Inkvoice and DocuSeal, first approve each service in **Admin → Network access → Provider addresses**. Leave unused services unconfigured. The setup form and server both require an approved destination before accepting a credential. See [provider addresses](../OPERATIONS.md#provider-addresses).

Open **Admin → Integrations** as the protected Administrator. Start from the public hostname for Google consent. Use only dedicated development credentials and synthetic data. Do not use a mailbox that can receive actual customer correspondence. Never put credentials in chat, a change reason or a screenshot.

1. Choose **Set up**, enter the profile and a short reason, confirm your Jasper One password and select **Save locally**. The VM encrypts the profile. Saving alone makes no provider call.
2. Choose **Connect** on that card and confirm the development check. Gmail continues to Google. The other checks read the provider's current account endpoint.
3. Look for **Access verified** and its timestamp. This records a successful check at that time. **Check access** requests a fresh check. Neither enables automatic imports, work authorization, signing or payments.
4. Only Gmail offers **Import new test mail**. See the limits below. Open **Service → Correspondence** to review the results.

**Disconnect** removes local verification and any Google refresh grant. The encrypted setup stays available. **Replace** requires all setup fields and removes prior local authorization. **Clear** removes current profile contents. These actions retain review history, existing inbox items and audit evidence. Revoke credentials separately at the issuer. An old consent request cannot overwrite a newer profile.

## Gmail

### Keep an existing Gmail connection

Jasper One requests offline access and refreshes Google access tokens on demand. Google controls how long the underlying grant remains valid. [External testing grants for Gmail expire after seven days](https://support.google.com/cloud/answer/15549945). For an ongoing business connection using the same client, use this path when the Google project is ready for a wider audience.

1. Open [Google Auth Platform → Audience](https://console.cloud.google.com/auth/audience). Confirm the project and its current publishing status. If already **In production**, no publishing change is needed. Otherwise, review the audience change first. **Publish app** lifts the test-user restriction and makes the Google consent flow available beyond the test list. It does not publish Jasper One or grant automatic access to the mailbox.
2. Complete any [restricted-scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification) Google requires. Keep the single Gmail read-only scope. If the project must remain test-only, leave it in Testing and renew when necessary.
3. After leaving Testing, use **Admin → Integrations** → **Gmail → Keep Gmail connected → Renew Gmail consent** to request a fresh offline grant. Select the same mailbox. Existing messages, customer links and the import checkpoint stay in place. Confirm **Access verified** and use **Check access**. A grant can still expire or be revoked.
4. For a different web client on the same mailbox, register the same redirect URI and choose **Switch Google client**. Jasper One holds the candidate in encrypted storage, keeps the previous client until consent succeeds and rejects a mailbox mismatch. Use this for client migration. **Replace**, **Clear** and **Disconnect** can reset the checkpoint and skip unimported messages.

This controls authorization only. New mail still requires a manual import. The Google project configuration is managed outside Jasper One.

### Google audience for a regular Gmail account

Choose **External** on the Audience screen and click **Next**. Internal requires a Google Cloud organization. You can finish setup with an ordinary Google account. Keep the external app in **Testing** so only listed testers can grant Gmail access. You do not need to publish it for this test.

1. Finish the [Google Auth Platform wizard](https://console.cloud.google.com/auth/overview). Use **Jasper One Development** as the app name, select a support email you control, provide a contact email, acknowledge the policy if you agree and click **Create**.
2. Open [Audience](https://console.cloud.google.com/auth/audience) in the same project. Under **Test users**, click **Add users**, enter the exact Gmail address of the dedicated development mailbox and click **Save**. Add the mailbox even if you already supplied the same address as a support contact.
3. With Gmail read access, [External testing consent expires after seven days](https://support.google.com/cloud/answer/15549945), including offline authorization. If the check fails after expiry, use **Keep Gmail connected → Renew Gmail consent**. Avoid disconnecting just to renew access, since disconnecting resets the baseline on the next connection.

For a new app used exclusively by its creator, Google also offers [Personal mode](https://support.google.com/cloud/answer/15544987). It avoids the seven-day expiry and permits only the creating account. The choice is permanent. Existing External apps cannot switch to Personal. Continue with External if the Cloud account and the test mailbox differ.

### Configure the Google project

1. Confirm the project name in the top bar. Open the [Gmail API library entry](https://console.cloud.google.com/apis/library/gmail.googleapis.com) and click **Enable**. If you see **Manage**, the API is already enabled.
2. Open [Data Access](https://console.cloud.google.com/auth/scopes) → **Add or remove scopes**. Find and select only the [Gmail read-only scope](https://developers.google.com/workspace/gmail/api/auth/scopes), then click **Update** and **Save**.

   `https://www.googleapis.com/auth/gmail.readonly`

3. Open [Clients](https://console.cloud.google.com/auth/clients) → **Create client** → **Web application**. Name it **Jasper One Development Web**. Leave **Authorized JavaScript origins** empty. Under **Authorized redirect URIs**, click **Add URI** and enter the exact Google redirect URI shown in Integrations on your approved public hostname. For example, an installation at `office.example.com` would use the following address.

   `https://office.example.com/oauth/google`

4. Click **Create**. Keep the client ID and client secret available securely for the next step. [Google shows the secret only at creation](https://developers.google.com/identity/protocols/oauth2/web-server). If you missed it, create a new dedicated web client and use its matching ID and secret.

### Connect and verify

1. Sign in to **Admin → Integrations** as the Administrator on the public hostname. Select **Set up Gmail** or **Replace Gmail**.
2. Enter the test mailbox address, client ID and client secret in Jasper One. Enter a reason and your current Jasper One Administrator password, then select **Save locally**. Choose **Connect Gmail** in the same signed-in browser, select the configured account and grant [Gmail read-only access](https://developers.google.com/workspace/gmail/api/auth/scopes). Use a dedicated client with no additional grants. The [web server flow](https://developers.google.com/identity/protocols/oauth2/web-server) requests offline access. State is one-use, bound to the administrator session, protected with PKCE and valid for ten minutes. The return page removes the query before calling Jasper One. Ensure any upstream access logs exclude OAuth query parameters.
3. Confirm the [mailbox profile](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users/getProfile) check succeeded. First connection records the current history ID. Send a short synthetic test message to the mailbox **after** that check. Select **Import new test mail**. Unmatched messages enter shared review. New incoming Inbox threads can link by exact active contact email when only one eligible customer matches. A unique participant on an already linked thread may follow its customer link. A match never authenticates a sender or authorizes work. Website inquiries delivered as sent mail with the [GENERAL INQUIRY] subject prefix receive a review notice. Create the opportunity manually after confirming the customer.
4. In Correspondence, check sender and subject. Current links appear in customer Recent activity and Activity as **Email linked**. Select **View correspondence** to open the individual message. The timestamp records the association. Changing a link moves the entry to the correct customer. The review history retains earlier decisions. Link a customer by name or dismiss the message with a reason. Use **Linked** to correct or remove an association and **Dismissed** to reopen it. Each decision affects one message. Both roles can read message text inside **View conversation**. The queue shows headers only. Text is extracted locally from the encrypted message, preferring plain text. No attachments, active HTML, remote images or raw downloads are served. Each displayed message is limited to 64,000 characters.

**Enable automatic sync** only for an isolated test mailbox. This is off by default, including after upgrade. The existing timer checks about once a minute. **Pause automatic sync** keeps the checkpoint and manual import. Check the last result and next due time on the Gmail card. A transient failure retries once after at least two minutes. Review the account and connection before re-enabling after a pause. If you see an expired history error, preserve the checkpoint and stop. Window recovery is outstanding. Disconnecting and reconnecting intentionally skips the disconnected interval.

Each check processes up to ten additions at complete [history record](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.history/list) boundaries. Oversized single history records pause the batch. Eligible originals up to 1 MiB are encrypted. Larger, missing and malformed responses enter review. Drafts, spam and trash remain suppressed. Open **Customers → customer → Correspondence** for linked messages, then **View conversation** for that customer's thread. Dates indicate local ingestion. Full mailbox state, attachment retrieval, sending and authenticated website routing are outstanding. See [qualification](../STAGE-7-DIRECT.md).

## Inkvoice

Use the approved Inkvoice site. In Settings → API and webhooks generate a dedicated [scoped bearer token](https://docs.inkvoice.app/api/integrations). Disable full access. Use read access for quotes, invoices and customers. Only [optional outbound customer sync](../STAGE-7-LINKS.md#customer-sync) needs customer create and update permissions. Leave writes off during the existing JO7-01 test. Jasper One checks [GET /api/v1/auth/me](https://docs.inkvoice.app/api/authentication). The account check does not prove record-level permissions or compatibility with a particular instance version.

## DocuSeal

With monitoring enabled, **Signer roles** configures [customer matching](../STAGE-7-LINKS.md#automatic-matching). Changes require Administrator reauthentication and a reason. Keep only customer-side role names. A role never establishes signing authority.

Use the approved DocuSeal site. Get a separate development API key in Settings → API. Prefer [test mode](https://www.docuseal.com/resources/use-test-mode) where supported. Jasper One sends the [X-Auth-Token header](https://www.docuseal.com/docs/api) to the self-hosted [GET /api/user route](https://github.com/docusealco/docuseal/blob/master/config/routes.rb) and checks the [account response](https://github.com/docusealco/docuseal/blob/master/app/controllers/api/users_controller.rb). Version and edition support require an actual owner check.

## Recovery and remaining work

- On a login redirect, access denial or unfamiliar response, verify the approved hostname, API version, access gateway and permissions. No redirects are followed and raw provider responses are never displayed. Do not broaden permissions or disable access protection to force a successful check.
- On unknown save status, refresh and check the revision. For unreadable storage, recover the original VM key before changing settings. Settings and change reasons are encrypted separately. Application backups must retain the key and database together.
- Billing and signature account checks never list records. The internal reconciliation service accepts normalized fixture evidence for a specific customer, order and scope revision. Trusted preactivation creations remain excluded. Unknown associations and uncertain evidence stay in review. No public webhook, historical enumeration, automatic authority or invoice settlement is enabled. O04 and O07 must establish trustworthy creation-time filtering or scoped authenticated events and the exact coverage contract first.
- A successful development check grants no production activation. The production cutoff, mailbox window, write permissions, integrated owner review and physical-device checks remain separate.
