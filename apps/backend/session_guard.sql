-- Run as postgres in a transaction after provisioning rr_migrator.
CREATE SCHEMA IF NOT EXISTS rr_auth AUTHORIZATION postgres;
REVOKE ALL ON SCHEMA rr_auth FROM PUBLIC;
CREATE OR REPLACE FUNCTION rr_auth.session_is_active(p_user_id uuid, p_session_id uuid)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog
AS $$
    SELECT EXISTS (
        SELECT 1 FROM auth.sessions AS s
        WHERE s.id = p_session_id AND s.user_id = p_user_id
          AND (s.not_after IS NULL OR s.not_after > now())
    );
$$;
REVOKE ALL ON FUNCTION rr_auth.session_is_active(uuid,uuid) FROM PUBLIC;
GRANT USAGE ON SCHEMA rr_auth TO rr_migrator;
GRANT EXECUTE ON FUNCTION rr_auth.session_is_active(uuid,uuid) TO rr_migrator;
