-- PFE Career Manager 2027 — Supabase PostgreSQL schema
-- Run in the SQL editor of a NEW private project. Every exposed table uses RLS.
-- No service-role key is used by the Streamlit client.

CREATE TABLE IF NOT EXISTS public.job_offers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  code text NOT NULL,
  company text NOT NULL,
  title text NOT NULL,
  domain text,
  city text, country text, company_website text, company_context text,
  source_url text, application_url text, application_email text, channel text,
  skills text[] NOT NULL DEFAULT '{}',
  description text, requirements text,
  priority text NOT NULL DEFAULT 'Moyenne',
  deadline date,
  status text NOT NULL DEFAULT 'À analyser',
  verified boolean NOT NULL DEFAULT false,
  source_checked_at date, notes text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(user_id, code), UNIQUE(user_id, id)
);

CREATE TABLE IF NOT EXISTS public.applications (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  offer_id uuid NOT NULL,
  status text NOT NULL DEFAULT 'À préparer',
  submitted_at timestamptz,
  last_contact_at timestamptz,
  followup_at date,
  cv_url text, motivation_url text, draft_url text, notes text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(user_id, offer_id), UNIQUE(user_id, id),
  FOREIGN KEY(user_id, offer_id) REFERENCES public.job_offers(user_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.application_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  application_id uuid NOT NULL,
  kind text NOT NULL, detail text,
  happened_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY(user_id, application_id) REFERENCES public.applications(user_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.documents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  application_id uuid NOT NULL,
  kind text, url text NOT NULL, label text,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY(user_id, application_id) REFERENCES public.applications(user_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.email_threads (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  application_id uuid NOT NULL,
  thread_url text, sender text, subject text,
  direction text, received_at timestamptz, summary text,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY(user_id, application_id) REFERENCES public.applications(user_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS public.tasks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  application_id uuid,
  title text NOT NULL, due_at date,
  status text NOT NULL DEFAULT 'À faire', notes text,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY(user_id, application_id) REFERENCES public.applications(user_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_offers_user_created ON public.job_offers(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_apps_user_created ON public.applications(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_user_app ON public.application_events(user_id, application_id);
CREATE INDEX IF NOT EXISTS idx_tasks_user_due ON public.tasks(user_id, due_at);

ALTER TABLE public.job_offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.application_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_threads ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tasks ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.job_offers, public.applications, public.application_events,
  public.documents, public.email_threads, public.tasks FROM anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.job_offers, public.applications,
  public.application_events, public.documents, public.email_threads, public.tasks TO authenticated;

-- Only owner can see/write each record. Child rows also have ownership FKs.
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['job_offers','applications','application_events','documents','email_threads','tasks'] LOOP
    EXECUTE format('DROP POLICY IF EXISTS owner_select ON public.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS owner_insert ON public.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS owner_update ON public.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS owner_delete ON public.%I', t);
    EXECUTE format('CREATE POLICY owner_select ON public.%I FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()))', t);
    EXECUTE format('CREATE POLICY owner_insert ON public.%I FOR INSERT TO authenticated WITH CHECK (user_id = (SELECT auth.uid()))', t);
    EXECUTE format('CREATE POLICY owner_update ON public.%I FOR UPDATE TO authenticated USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()))', t);
    EXECUTE format('CREATE POLICY owner_delete ON public.%I FOR DELETE TO authenticated USING (user_id = (SELECT auth.uid()))', t);
  END LOOP;
END $$;
