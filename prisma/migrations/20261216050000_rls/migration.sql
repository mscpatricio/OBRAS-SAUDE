-- Hand-written migration: Row Level Security (spec 2.3, rule 4 — defence in depth).
--
-- How it works
--   The helpers in src/lib/db run every request inside a transaction that does
--     SELECT set_config('app.user_id', ..., true), ... ('app.clinic_id'), ... ('app.role')
--     SET LOCAL ROLE autuam_app
--   so the policies below see who is asking, even if the application's login
--   user owns the tables (owners bypass RLS; autuam_app does not).
--   Migrations, the seed and background jobs run as the owner and are not
--   filtered by these policies.
--
-- The rules mirror the application checks in src/lib/db/access.ts:
--   * tenant: row.clinicId = session clinic, and the membership is active;
--   * link: THERAPIST -> active CareTeamMember, PARENT -> Guardianship,
--           TEACHER -> SchoolAccess not revoked and not expired;
--   * CLINIC_ADMIN manages patients but reads no clinical content;
--   * visibility: TEACHER sees SCHOOL; PARENT sees FAMILY and SCHOOL;
--                 THERAPIST sees everything of linked patients.

-- ---------------------------------------------------------------------------
-- Session context
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION app_user_id() RETURNS text
LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.user_id', true), '') $$;

CREATE OR REPLACE FUNCTION app_clinic_id() RETURNS text
LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.clinic_id', true), '') $$;

CREATE OR REPLACE FUNCTION app_role() RETURNS text
LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('app.role', true), '') $$;

CREATE OR REPLACE FUNCTION app_has_membership() RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT EXISTS (
    SELECT 1 FROM "Membership" m
    WHERE m."userId" = app_user_id()
      AND m."clinicId" = app_clinic_id()
      AND m.role::text = app_role()
      AND m.active
  )
$$;

CREATE OR REPLACE FUNCTION app_can_access_patient(p_patient_id text, p_clinic_id text) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT p_clinic_id = app_clinic_id()
    AND app_has_membership()
    AND CASE app_role()
      WHEN 'CLINIC_ADMIN' THEN true
      WHEN 'THERAPIST' THEN EXISTS (
        SELECT 1 FROM "CareTeamMember" c
        WHERE c."patientId" = p_patient_id AND c."userId" = app_user_id() AND c.active
      )
      WHEN 'PARENT' THEN EXISTS (
        SELECT 1 FROM "Guardianship" g
        WHERE g."patientId" = p_patient_id AND g."userId" = app_user_id()
      )
      WHEN 'TEACHER' THEN EXISTS (
        SELECT 1 FROM "SchoolAccess" s
        WHERE s."patientId" = p_patient_id AND s."userId" = app_user_id()
          AND s."revokedAt" IS NULL
          -- Prisma stores DateTime as UTC in timestamp-without-time-zone columns.
          AND (s."expiresAt" IS NULL OR s."expiresAt" > (now() AT TIME ZONE 'UTC'))
      )
      ELSE false
    END
$$;

-- Clinical content: linked professionals and families, never the admin role.
CREATE OR REPLACE FUNCTION app_can_read_clinical(p_patient_id text, p_clinic_id text) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT app_role() IN ('THERAPIST', 'PARENT', 'TEACHER')
    AND app_can_access_patient(p_patient_id, p_clinic_id)
$$;

CREATE OR REPLACE FUNCTION app_can_read_visibility(p_visibility "Visibility") RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT CASE app_role()
    WHEN 'THERAPIST' THEN true
    WHEN 'PARENT' THEN p_visibility IN ('FAMILY', 'SCHOOL')
    WHEN 'TEACHER' THEN p_visibility = 'SCHOOL'
    ELSE false
  END
$$;

CREATE OR REPLACE FUNCTION app_is_clinic_admin() RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT app_role() = 'CLINIC_ADMIN' AND app_has_membership()
$$;

-- ---------------------------------------------------------------------------
-- Patient
-- ---------------------------------------------------------------------------
ALTER TABLE "Patient" ENABLE ROW LEVEL SECURITY;

CREATE POLICY patient_select ON "Patient" FOR SELECT TO autuam_app
  USING (app_can_access_patient(id, "clinicId"));
CREATE POLICY patient_insert ON "Patient" FOR INSERT TO autuam_app
  WITH CHECK ("clinicId" = app_clinic_id() AND app_is_clinic_admin());
CREATE POLICY patient_update ON "Patient" FOR UPDATE TO autuam_app
  USING ("clinicId" = app_clinic_id() AND app_is_clinic_admin())
  WITH CHECK ("clinicId" = app_clinic_id() AND app_is_clinic_admin());

-- ---------------------------------------------------------------------------
-- TimelineEntry
-- ---------------------------------------------------------------------------
ALTER TABLE "TimelineEntry" ENABLE ROW LEVEL SECURITY;

CREATE POLICY entry_select ON "TimelineEntry" FOR SELECT TO autuam_app
  USING (app_can_read_clinical("patientId", "clinicId") AND app_can_read_visibility(visibility));
CREATE POLICY entry_insert ON "TimelineEntry" FOR INSERT TO autuam_app
  WITH CHECK (
    app_can_read_clinical("patientId", "clinicId")
    AND app_can_read_visibility(visibility)
    AND "authorId" = app_user_id()
  );
CREATE POLICY entry_update ON "TimelineEntry" FOR UPDATE TO autuam_app
  USING (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"))
  WITH CHECK (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"));

-- ---------------------------------------------------------------------------
-- Report: families and schools only see their own released, approved type.
-- ---------------------------------------------------------------------------
ALTER TABLE "Report" ENABLE ROW LEVEL SECURITY;

CREATE POLICY report_select ON "Report" FOR SELECT TO autuam_app
  USING (
    app_can_read_clinical("patientId", "clinicId")
    AND (
      app_role() = 'THERAPIST'
      OR (app_role() = 'PARENT' AND type = 'PARENT_SUMMARY' AND status IN ('APPROVED', 'SHARED'))
      OR (app_role() = 'TEACHER' AND type = 'SCHOOL_PEI_GUIDANCE' AND status IN ('APPROVED', 'SHARED'))
    )
  );
CREATE POLICY report_insert ON "Report" FOR INSERT TO autuam_app
  WITH CHECK (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"));
CREATE POLICY report_update ON "Report" FOR UPDATE TO autuam_app
  USING (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"))
  WITH CHECK (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"));

-- ---------------------------------------------------------------------------
-- Alert: therapists of the patient only.
-- ---------------------------------------------------------------------------
ALTER TABLE "Alert" ENABLE ROW LEVEL SECURITY;

CREATE POLICY alert_select ON "Alert" FOR SELECT TO autuam_app
  USING (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"));
CREATE POLICY alert_update ON "Alert" FOR UPDATE TO autuam_app
  USING (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"))
  WITH CHECK (app_role() = 'THERAPIST' AND app_can_read_clinical("patientId", "clinicId"));

-- ---------------------------------------------------------------------------
-- Supabase API roles: the app never uses PostgREST, so close every table in
-- `public` to anon/authenticated (otherwise tables without RLS, such as
-- Membership or ConsentRecord, would be readable through the Supabase API).
-- ---------------------------------------------------------------------------
DO $$
DECLARE
  r TEXT;
BEGIN
  FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', r);
      EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', r);
      EXECUTE format('REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM %I', r);
      EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM %I', r);
      EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE EXECUTE ON FUNCTIONS FROM %I', r);
    END IF;
  END LOOP;
END
$$;
