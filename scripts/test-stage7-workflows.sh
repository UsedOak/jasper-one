#!/bin/bash
# Isolated demonstration. All provider traffic is mocked by the test cases.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -XAt -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]] || {
    echo 'Run inside pg_virtualenv -v 18' >&2
    exit 1
}
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_SECRET JASPER_HOSTS=localhost JASPER_MODE=development
createdb jasperone
python backend/manage.py test --noinput -v 2 \
    core.test_provider_sync.Monitoring.test_website_payment_first \
    core.test_provider_sync.Monitoring.test_website_signatures_first \
    core.test_provider_sync.Monitoring.test_synthetic_evidence \
    core.test_provider_sync.Monitoring.test_synthetic_kickoff \
    core.test_provider_sync.Monitoring.test_synthetic_stages \
    core.test_provider_sync.Monitoring.test_template_infrastructure \
    core.test_provider_sync.Monitoring.test_template_website \
    core.test_provider_sync.Monitoring.test_project_execution \
    workflows.test_rules.KickoffTemplate \
    core.test_provider_discovery.Discovery.test_explicit_invoice_purpose \
    core.test_provider_sync.Monitoring.test_pdf_boundary \
    core.test_kickoff core.test_mail_sync
