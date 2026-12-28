<p align="center">
  <img src="docs/assets/jasper-one.png" width="96" height="96" alt="Jasper IT Solutions">
</p>

<h1 align="center">Jasper One</h1>
<p align="center"><strong>Business and IT service management on your own server</strong></p>
<p align="center">
  <a href="docs/INSTALLATION.md">Installation</a> ·
  <a href="docs/USER-GUIDE.md">User guide</a> ·
  <a href="docs/OPERATIONS.md">Administration</a> ·
  <a href="docs/MAINTAINERS.md">Technical guide</a>
</p>

Jasper One brings customer relationships, projects, equipment and support requests into one private workspace. Start with a customer, follow an inquiry from quote to delivery, and keep the service history attached to the equipment and site where the work happened.

![Customer directory with contact records and relationship filters](docs/assets/customers.png)

## From inquiry to ongoing support

- **Customers and opportunities** — Find contacts, locations, quotes and conversations in context.
- **Projects and workflows** — Track prerequisites, commitments, deadlines and approvals. Review blocked work from Overview.
- **Service and equipment** — Record tickets, work orders, warranties and configuration history. Scan existing equipment labels in the field.
- **Files and credentials** — Keep documents with their records and restrict access to protected credentials separately.
- **Reporting** — Review the pipeline, service activity, equipment and integration status. Inspect how each measure is calculated.

| Service queue | Reporting |
| --- | --- |
| ![Service tickets in dark mode](docs/assets/service.png) | ![Pipeline measures in dark mode](docs/assets/reports.png) |

<details>
<summary>Mobile notifications</summary>
<p align="center"><img src="docs/assets/notifications.png" width="300" alt="Personal notification inbox on a phone"></p>
</details>

Screenshots show fictional records.

## How it runs

Jasper One runs on a dedicated Ubuntu Server 26.04 x86-64 host. A Django application serves the responsive React workspace over HTTPS. PostgreSQL, files and credentials stay on the host. Encrypted backups can go to an independent mount or an SFTP destination.

Gmail handles correspondence. Inkvoice remains authoritative for quotes, invoices and payments. DocuSeal remains authoritative for signatures. Provider status and permission to begin work are separate decisions.

## Access from your own domain

Use a LAN address alone or enter your own hostname during installation. The Administrator can also manage domains in **Admin → Network access** before or after activation. See [custom domains](docs/INSTALLATION.md#custom-domains) for DNS, TLS and proxy requirements.

Inkvoice and DocuSeal are optional. Each needs its own approved HTTPS hostname in [Network access](docs/INSTALLATION.md#provider-addresses) before Integrations accepts credentials. Leaving one blank keeps that service off.

## Getting started

Download the [private v1.0.3 release](https://github.com/UsedOak/jasper-one/releases/tag/v1.0.3) and follow the [installation guide](docs/INSTALLATION.md). On a new production host, review Business settings and open **Admin → Activate Jasper One**. An independent backup is recommended. The Administrator can explicitly accept the risk of proceeding without one. See [first activation](docs/OPERATIONS.md#one-time-activation).

| I want to… | Guide |
|---|---|
| Review work, manage a project or handle a ticket | [Daily workflows](docs/USER-GUIDE.md) |
| Set access, branding, backup and recovery | [Administrator guide](docs/OPERATIONS.md) |
| Understand the application and its dependencies | [Technical guide](docs/MAINTAINERS.md) |
| Check changes between versions | [Release history](CHANGELOG.md) |

Private software by Jasper IT Solutions.
