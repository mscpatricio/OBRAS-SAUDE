-- Hand-written migration: database rules from spec section 5.
--
-- 1. AuditLog is insert-only.
-- 2. Report.contentMd cannot change once the report is APPROVED or SHARED.
--
-- Two layers protect AuditLog:
--   a) privileges: the application role `autuam_app` may INSERT and SELECT
--      only (no UPDATE, DELETE or TRUNCATE);
--   b) a trigger that rejects UPDATE and DELETE for every role, including the
--      table owner. Supabase connections often run as the owner, which
--      ignores (a), so (b) is what actually guarantees the rule there.

-- ---------------------------------------------------------------------------
-- Application role
-- ---------------------------------------------------------------------------
-- NOLOGIN group role. The runtime login user is granted membership in it
-- (see README / DEPLOY.md), so the privileges below apply to the app.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'autuam_app') THEN
    CREATE ROLE autuam_app NOLOGIN;
  END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO autuam_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO autuam_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO autuam_app;

-- ---------------------------------------------------------------------------
-- 1. AuditLog: insert-only
-- ---------------------------------------------------------------------------
REVOKE UPDATE, DELETE, TRUNCATE ON "AuditLog" FROM autuam_app;
REVOKE UPDATE, DELETE, TRUNCATE ON "AuditLog" FROM PUBLIC;

-- Supabase API roles, when present.
DO $$
DECLARE
  r TEXT;
BEGIN
  FOREACH r IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('REVOKE UPDATE, DELETE, TRUNCATE ON "AuditLog" FROM %I', r);
    END IF;
  END LOOP;
END
$$;

CREATE OR REPLACE FUNCTION audit_log_block_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'AuditLog is append-only: % is not allowed', TG_OP
    USING ERRCODE = 'insufficient_privilege';
END;
$$;

CREATE TRIGGER audit_log_no_update
  BEFORE UPDATE ON "AuditLog"
  FOR EACH ROW EXECUTE FUNCTION audit_log_block_mutation();

CREATE TRIGGER audit_log_no_delete
  BEFORE DELETE ON "AuditLog"
  FOR EACH ROW EXECUTE FUNCTION audit_log_block_mutation();

CREATE TRIGGER audit_log_no_truncate
  BEFORE TRUNCATE ON "AuditLog"
  FOR EACH STATEMENT EXECUTE FUNCTION audit_log_block_mutation();

-- ---------------------------------------------------------------------------
-- 2. Report: an APPROVED or SHARED report is immutable
-- ---------------------------------------------------------------------------
-- Spec 3/Module D: "Documento aprovado é imutável. Correção = nova versão",
-- so corrections create a new row (previousId) and this one is preserved.
-- Locked once APPROVED or SHARED:
--   * contentMd and contentHash cannot change;
--   * status may only move APPROVED -> SHARED (otherwise a report could be
--     moved back to DRAFT_AI and then edited, bypassing the rule);
--   * the row cannot be deleted.
CREATE OR REPLACE FUNCTION report_enforce_immutability() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status NOT IN ('APPROVED', 'SHARED') THEN
    IF TG_OP = 'DELETE' THEN
      RETURN OLD;
    END IF;
    RETURN NEW;
  END IF;

  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'Report % is % and cannot be deleted', OLD.id, OLD.status
      USING ERRCODE = 'check_violation';
  END IF;

  IF NEW."contentMd" IS DISTINCT FROM OLD."contentMd"
     OR NEW."contentHash" IS DISTINCT FROM OLD."contentHash" THEN
    RAISE EXCEPTION 'Report % is % and its content is immutable; create a new version instead',
      OLD.id, OLD.status
      USING ERRCODE = 'check_violation';
  END IF;

  IF NEW.status IS DISTINCT FROM OLD.status
     AND NOT (OLD.status = 'APPROVED' AND NEW.status = 'SHARED') THEN
    RAISE EXCEPTION 'Report % cannot go from % to %', OLD.id, OLD.status, NEW.status
      USING ERRCODE = 'check_violation';
  END IF;

  RETURN NEW;
END;
$$;

CREATE TRIGGER report_immutable_update
  BEFORE UPDATE ON "Report"
  FOR EACH ROW EXECUTE FUNCTION report_enforce_immutability();

CREATE TRIGGER report_immutable_delete
  BEFORE DELETE ON "Report"
  FOR EACH ROW EXECUTE FUNCTION report_enforce_immutability();
