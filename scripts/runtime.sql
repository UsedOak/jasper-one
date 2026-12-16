GRANT SELECT ON auth_user, core_event TO jasperone;
GRANT USAGE ON SEQUENCE customers_number_seq TO jasperone;
GRANT SELECT, INSERT, UPDATE ON customers_customer, customers_contact, customers_person,
    customers_location, customers_opportunity TO jasperone;
GRANT SELECT, INSERT ON customers_activity TO jasperone;
GRANT UPDATE(last_login) ON auth_user TO jasperone;
GRANT INSERT ON core_event TO jasperone;
GRANT SELECT, INSERT, UPDATE, DELETE ON django_session, core_attempt TO jasperone;

GRANT SELECT, INSERT ON customers_merge TO jasperone;

GRANT SELECT, INSERT ON files_blob, files_revision, files_event TO jasperone;
GRANT SELECT, INSERT, UPDATE ON files_node TO jasperone;
GRANT SELECT, INSERT, UPDATE, DELETE ON files_link TO jasperone;
