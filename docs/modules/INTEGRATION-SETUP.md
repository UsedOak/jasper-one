# Development connections · 0.7.0-dev.2

## First connection

Open [Admin → Integrations](https://one.jasperitfl.com/admin/integrations) as the protected Administrator. Start from the public hostname for Google consent. Use only dedicated development credentials and synthetic data. Do not use a mailbox that can receive actual customer correspondence. Never put credentials in chat, a change reason or a screenshot.

1. Choose **Set up**, enter the profile and a short reason, confirm your Jasper One password and select **Save locally**. The VM encrypts the profile. Saving alone makes no provider call.
2. Choose **Connect** on that card and confirm the development check. Gmail continues to Google. The other checks read the provider's current account endpoint.
3. Look for **Access verified** and its timestamp. This records a successful check at that time. **Check access** requests a fresh check. Neither enables automatic imports, work authorization, signing or payments.
4. Only Gmail offers **Import new test mail**. See the limits below. Open **Service → Correspondence** to review the results.

**Disconnect** removes local verification and any Google refresh grant. The encrypted setup stays available. **Replace** requires all setup fields and removes prior local authorization. **Clear** removes current profile contents. These actions retain review history, existing inbox items and audit evidence. Revoke credentials separately at the issuer. An old consent request cannot overwrite a newer profile.

## Gmail

### Google audience for a regular Gmail account

Choose **External** on the Audience screen and click **Next**. Internal requires a Google Cloud organization. You can finish setup with an ordinary Google account. Keep the external app in **Testing** so only listed testers can grant Gmail access. You do not need to publish it for this test.

1. Finish the [Google Auth Platform wizard](https://console.cloud.google.com/auth/overview). Use **Jasper One Development** as the app name, select a support email you control, provide a contact email, acknowledge the policy if you agree and click **Create**.
2. Open [Audience](https://console.cloud.google.com/auth/audience) in the same project. Under **Test users**, click **Add users**, enter the exact Gmail address of the dedicated development mailbox and click **Save**. Add the mailbox even if you already supplied the same address as a support contact.
3. With Gmail read access, [External testing consent expires after seven days](https://support.google.com/cloud/answer/15549945), including offline authorization. If the check fails after expiry, use **Connect Gmail** again and repeat consent. Avoid disconnecting just to renew access, since disconnecting resets the baseline on the next connection.

For a new app used exclusively by its creator, Google also offers [Personal mode](https://support.google.com/cloud/answer/15544987). It avoids the seven-day expiry and permits only the creating account. The choice is permanent. Existing External apps cannot switch to Personal. Continue with External if the Cloud account and the test mailbox differ.

### Configure the Google project

1. Confirm the project name in the top bar. Open the [Gmail API library entry](https://console.cloud.google.com/apis/library/gmail.googleapis.com) and click **Enable**. If you see **Manage**, the API is already enabled.
2. Open [Data Access](https://console.cloud.google.com/auth/scopes) → **Add or remove scopes**. Find and select only the [Gmail read-only scope](https://developers.google.com/workspace/gmail/api/auth/scopes), then click **Update** and **Save**.

   `https://www.googleapis.com/auth/gmail.readonly`

3. Open [Clients](https://console.cloud.google.com/auth/clients) → **Create client** → **Web application**. Name it **Jasper One Development Web**. Leave **Authorized JavaScript origins** empty. Under **Authorized redirect URIs**, click **Add URI** and enter this exact address with no trailing slash.

   `https://one.jasperitfl.com/oauth/google`

4. Click **Create**. Keep the client ID and client secret available securely for the next step. [Google shows the secret only at creation](https://developers.google.com/identity/protocols/oauth2/web-server). If you missed it, create a new dedicated web client and use its matching ID and secret.

### Connect and verify

1. Sign in to [Admin → Integrations](https://one.jasperitfl.com/admin/integrations) as the Administrator on the public hostname. Select **Set up Gmail** or **Replace Gmail**.
2. Enter the test mailbox address, client ID and client secret in Jasper One. Enter a reason and your current Jasper One Administrator password, then select **Save locally**. Choose **Connect Gmail** in the same signed-in browser, select the configured account and grant [Gmail read-only access](https://developers.google.com/workspace/gmail/api/auth/scopes). Use a dedicated client with no additional grants. The [web server flow](https://developers.google.com/identity/protocols/oauth2/web-server) requests offline access. State is one-use, bound to the administrator session, protected with PKCE and valid for ten minutes. The return page removes the query before calling Jasper One. Ensure any upstream access logs exclude OAuth query parameters.
3. Confirm the [mailbox profile](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users/getProfile) check succeeded. First connection records the current history ID. Send a short synthetic test message to the mailbox **after** that check. Select **Import new test mail**. New messages enter review without any automatic customer or workflow action.
4. In Correspondence, check sender and subject. Link a customer by name or dismiss the message with a reason. Use **Linked** to correct or remove an association and **Dismissed** to reopen it. Each decision affects one message. Original bodies and attachments remain protected and have no browser download or rendering route.

A manual check supports at most four [history pages](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.history/list) of 25 changes, ten added messages and 64 KiB decoded RAW per message. Drafts, spam and trash stay out of the operator queue. Failed batches retain their last checkpoint. Expired history, missing messages and oversize batches need reconciliation. Stop and review the gap before disconnecting. Reconnecting after disconnect, replacement or clearing establishes a new baseline and skips the gap. No historical import, unattended retry, sending or label writes. The deployed website form and source authentication still require verification under O05.

## Inkvoice

Use the development instance at `https://billing.jasperitfl.com`. In Settings → API and webhooks generate a dedicated [scoped bearer token](https://docs.inkvoice.app/api/integrations). Disable full access. Request only read access for quotes, invoices and customers as available. Jasper One checks [GET /api/v1/auth/me](https://docs.inkvoice.app/api/authentication). The account check does not prove record-level permissions or compatibility with a particular instance version.

## DocuSeal

Use the development instance at `https://sign.jasperitfl.com`. Get a separate development API key in Settings → API. Prefer [test mode](https://www.docuseal.com/resources/use-test-mode) where supported. Jasper One sends the [X-Auth-Token header](https://www.docuseal.com/docs/api) to the self-hosted [GET /api/user route](https://github.com/docusealco/docuseal/blob/master/config/routes.rb) and checks the [account response](https://github.com/docusealco/docuseal/blob/master/app/controllers/api/users_controller.rb). Version and edition support require an actual owner check.

## Recovery and remaining work

- On a login redirect, access denial or unfamiliar response, verify the approved hostname, API version, access gateway and permissions. No redirects are followed and provider responses are never displayed. Do not broaden permissions or disable access protection to force a successful check.
- On unknown save status, refresh and check the revision. For unreadable storage, recover the original VM key before changing settings. Settings and change reasons are encrypted separately. Application backups must retain the key and database together.
- Billing and signature account checks never list records. The internal reconciliation service accepts normalized fixture evidence for a specific customer, order and scope revision. Trusted preactivation creations remain excluded. Unknown associations and uncertain evidence stay in review. No public webhook, historical enumeration, automatic authority or invoice settlement is enabled. O04 and O07 must establish trustworthy creation-time filtering or scoped authenticated events and the exact coverage contract first.
- A successful development check grants no production activation. The production cutoff, mailbox window, write permissions, integrated owner review and physical-device checks remain separate.
