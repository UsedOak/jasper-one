GRANT SELECT, INSERT ON foundation_audit, foundation_business TO jasperone;
GRANT SELECT, INSERT ON notifications_alertoverride, notifications_notificationlog TO jasperone;
GRANT SELECT, INSERT ON notifications_notification TO jasperone;
GRANT UPDATE (read_at, dismissed_at, resolved_at, resolution, version) ON notifications_notification TO jasperone;
GRANT SELECT, INSERT ON notifications_pushsubscription TO jasperone;
GRANT UPDATE (label, endpoint, endpoint_hash, p256dh, auth, last_seen, last_success, failures, disabled_at, failure, version, generation) ON notifications_pushsubscription TO jasperone;
GRANT SELECT, INSERT ON notifications_pushdelivery TO jasperone;
GRANT UPDATE (status, not_before, attempts, next_attempt, lease_owner, lease_expires, last_attempt, last_status, failure, sent_at) ON notifications_pushdelivery TO jasperone;
GRANT USAGE ON SEQUENCE equipment_number_seq TO jasperone;
GRANT SELECT, INSERT ON equipment_attachment, equipment_event, equipment_backup TO jasperone;
GRANT SELECT, INSERT ON credentials_event TO jasperone;
GRANT SELECT, INSERT, UPDATE (customer_id, location_id, project_id, website_id, asset_id, expiry, archived, actor_id, version, key_version, sealed, updated)
    ON credentials_entry TO jasperone;
GRANT SELECT, INSERT, UPDATE ON equipment_warranty, equipment_label TO jasperone;
GRANT SELECT, INSERT, UPDATE ON equipment_asset TO jasperone;
GRANT SELECT ON auth_user, core_event TO jasperone;
GRANT USAGE ON SEQUENCE customers_number_seq TO jasperone;
GRANT SELECT, INSERT, UPDATE ON customers_customer, customers_contact, customers_person,
    customers_location, customers_opportunity TO jasperone;
GRANT SELECT, INSERT ON customers_activity TO jasperone;
GRANT SELECT, INSERT ON customers_guidance TO jasperone;
GRANT UPDATE(last_login) ON auth_user TO jasperone;
GRANT INSERT ON core_event TO jasperone;
GRANT SELECT, INSERT, UPDATE, DELETE ON django_session, core_attempt TO jasperone;

GRANT SELECT, INSERT ON customers_merge TO jasperone;

GRANT SELECT, INSERT ON files_blob, files_revision, files_event TO jasperone;
GRANT SELECT, INSERT, UPDATE ON files_node TO jasperone;
GRANT SELECT, INSERT, UPDATE, DELETE ON files_link TO jasperone;
GRANT SELECT, INSERT ON projects_siteevent, projects_sitematerial TO jasperone;
GRANT SELECT, INSERT, UPDATE (ended) ON projects_sitedomain TO jasperone;
GRANT USAGE ON SEQUENCE projects_number_seq TO jasperone;
GRANT SELECT, INSERT ON projects_event, projects_configuration, projects_material, projects_deployment TO jasperone;
GRANT SELECT, INSERT, UPDATE ON projects_website, projects_project, projects_milestone TO jasperone;
GRANT SELECT, INSERT ON workflows_recipe, workflows_log, workflows_signal, workflows_task, workflows_wire TO jasperone;
GRANT UPDATE (processed, retry, failures) ON workflows_signal TO jasperone;
GRANT UPDATE (recipe_id, config, state, activated, original, deadline, completed, version, escalated) ON workflows_task TO jasperone;
GRANT UPDATE (removed) ON workflows_wire TO jasperone;
GRANT USAGE ON SEQUENCE auth_user_id_seq TO jasperone;
GRANT INSERT (password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined),
      UPDATE (password,email,is_active) ON auth_user TO jasperone;
GRANT SELECT, INSERT, UPDATE (display,photo,retired,required,generation,version,theme,landing,activity,dashboard,notifications,search,vault_access)
    ON core_account TO jasperone;
GRANT USAGE ON SEQUENCE service_ticket_seq, service_order_seq, service_intake_seq TO jasperone;
GRANT SELECT, INSERT ON service_event TO jasperone;
GRANT SELECT, INSERT, UPDATE (version, title, description, status, priority, customer_id, ticket_id,
    assigned_id, updated, revision, archived, details) ON service_record TO jasperone;
GRANT SELECT, INSERT ON service_delivery, service_context TO jasperone;
GRANT UPDATE (opportunity_id) ON service_record TO jasperone;
GRANT SELECT, INSERT, UPDATE (version, sealed, updated) ON core_integrationsetting TO jasperone;
GRANT SELECT, INSERT ON core_integrationchange TO jasperone;
GRANT SELECT, INSERT, UPDATE (checkpoint) ON core_inboxstream TO jasperone;
GRANT SELECT, INSERT, UPDATE (status, customer_id, record_id, opportunity_id, version) ON core_inboxitem TO jasperone;
GRANT SELECT, INSERT ON core_inboxchange TO jasperone;
GRANT SELECT, INSERT, UPDATE (actor_id, enabled, due, lease, checked, failures, problem, imported)
    ON core_mailschedule TO jasperone;
GRANT SELECT, INSERT, UPDATE (version, state, observed, eligible, paid, snapshot_id, signal_id)
    ON core_websitegate TO jasperone;
GRANT SELECT, INSERT, UPDATE (version, active, due, lease, checked, failures, problem, snapshot_id)
    ON core_providerlink TO jasperone;
GRANT SELECT, INSERT, UPDATE (available, due, lease, checked, failures, problem)
    ON core_discoveryscan TO jasperone;
GRANT SELECT, INSERT, UPDATE (evidence_id) ON core_discoveryrecord TO jasperone;
GRANT USAGE ON SEQUENCE core_discoveryscan_id_seq, core_discoveryrecord_id_seq TO jasperone;
GRANT SELECT, INSERT, UPDATE (due, checked, revision, failures, problem, identity, fingerprint, pending)
    ON core_billingsync TO jasperone;
GRANT SELECT, INSERT ON configuration_settingsrevision, configuration_settingslog TO jasperone;
GRANT SELECT, INSERT ON configuration_categorydefinition, configuration_tagdefinition TO jasperone;
GRANT SELECT, INSERT, UPDATE (type) ON configuration_fielddefinition TO jasperone;
GRANT SELECT, INSERT, UPDATE, DELETE ON configuration_recordclassification, configuration_typedfieldvalue TO jasperone;
GRANT SELECT, INSERT ON configuration_brandlogo TO jasperone;
GRANT SELECT, INSERT, UPDATE (attempted,success,status,facts,reliable) ON core_observation TO jasperone;
GRANT SELECT, INSERT, UPDATE (state,updated) ON core_operation TO jasperone;
GRANT SELECT ON django_migrations TO jasperone;
GRANT SELECT, INSERT, UPDATE (verified,rehearsed,held) ON core_recoverypoint TO jasperone;
GRANT SELECT, INSERT ON core_networkrevision TO jasperone;
GRANT SELECT, INSERT, UPDATE ON projects_providerservice, projects_coverage, projects_renewaldecision TO jasperone;
GRANT SELECT, INSERT ON projects_termrevision, projects_renewalcheckpoint TO jasperone;
GRANT SELECT, INSERT ON finance_receipt, finance_revision, finance_mileage, finance_allocation TO jasperone;
GRANT SELECT, INSERT, UPDATE ON finance_expense, finance_work, finance_schedule, finance_occurrence TO jasperone;
GRANT SELECT, INSERT, UPDATE (released) ON finance_sourceclaim TO jasperone;
GRANT SELECT, INSERT ON finance_paymentreview, finance_paymentshare TO jasperone;
GRANT SELECT, INSERT, UPDATE ON projects_foregroundcheck TO jasperone;
GRANT SELECT, INSERT, DELETE ON customers_contactlocation TO jasperone;
GRANT SELECT, INSERT, UPDATE (link_id), DELETE ON files_linklocation TO jasperone;
GRANT SELECT, INSERT, UPDATE ON projects_sitepreview TO jasperone;
