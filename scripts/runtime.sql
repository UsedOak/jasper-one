GRANT SELECT ON auth_user, core_event TO jasperone;
GRANT UPDATE(last_login) ON auth_user TO jasperone;
GRANT INSERT ON core_event TO jasperone;
GRANT SELECT, INSERT, UPDATE, DELETE ON django_session, core_attempt TO jasperone;
