-- ============================================================================
-- Esquema de base de datos, RLS y Storage para la app de consulta documental.
-- Ejecutar en el SQL Editor de Supabase (o vía CLI).
-- ============================================================================

-- ── profiles ────────────────────────────────────────────────────────────────
create table if not exists public.profiles (
  id          uuid primary key references auth.users (id) on delete cascade,
  email       text,
  is_admin    boolean not null default false,
  created_at  timestamptz not null default now()
);

-- Crear fila de profile automáticamente al registrarse un usuario.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
  insert into public.profiles (id, email)
  values (new.id, new.email)
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ── documents ───────────────────────────────────────────────────────────────
create table if not exists public.documents (
  id            uuid primary key,
  title         text not null,
  filename      text,
  storage_path  text,
  status        text not null default 'processing',  -- processing | ready | error
  page_count    int,
  error         text,
  created_at    timestamptz not null default now()
);

-- ── document_pages ──────────────────────────────────────────────────────────
create table if not exists public.document_pages (
  id            uuid primary key default gen_random_uuid(),
  document_id   uuid not null references public.documents (id) on delete cascade,
  page_number   int not null,
  image_path    text not null,
  width         int,
  height        int,
  created_at    timestamptz not null default now(),
  unique (document_id, page_number)
);

-- ── conversations ───────────────────────────────────────────────────────────
create table if not exists public.conversations (
  id          uuid primary key,
  user_id     uuid not null references auth.users (id) on delete cascade,
  title       text,
  created_at  timestamptz not null default now()
);

-- ── messages ────────────────────────────────────────────────────────────────
create table if not exists public.messages (
  id               uuid primary key default gen_random_uuid(),
  conversation_id  uuid not null references public.conversations (id) on delete cascade,
  role             text not null,           -- user | assistant
  content          text not null,
  sources          jsonb not null default '[]'::jsonb,
  created_at       timestamptz not null default now()
);

create index if not exists idx_messages_conversation on public.messages (conversation_id, created_at);
create index if not exists idx_conversations_user on public.conversations (user_id, created_at desc);
create index if not exists idx_document_pages_doc on public.document_pages (document_id, page_number);

-- ============================================================================
-- Row Level Security
-- Nota: el backend usa la SERVICE ROLE KEY, que bypassa RLS. Estas políticas
-- protegen el acceso DIRECTO desde el cliente con la anon key.
-- ============================================================================
alter table public.profiles        enable row level security;
alter table public.documents       enable row level security;
alter table public.document_pages  enable row level security;
alter table public.conversations   enable row level security;
alter table public.messages        enable row level security;

-- profiles: cada usuario ve/edita su propia fila.
drop policy if exists "profiles_select_own" on public.profiles;
create policy "profiles_select_own" on public.profiles
  for select using (auth.uid() = id);

-- documents / document_pages: lectura para cualquier autenticado; escritura solo backend.
drop policy if exists "documents_select_auth" on public.documents;
create policy "documents_select_auth" on public.documents
  for select using (auth.role() = 'authenticated');

drop policy if exists "document_pages_select_auth" on public.document_pages;
create policy "document_pages_select_auth" on public.document_pages
  for select using (auth.role() = 'authenticated');

-- conversations: solo las del propio usuario.
drop policy if exists "conversations_own" on public.conversations;
create policy "conversations_own" on public.conversations
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- messages: solo los de conversaciones propias.
drop policy if exists "messages_own" on public.messages;
create policy "messages_own" on public.messages
  for all using (
    exists (
      select 1 from public.conversations c
      where c.id = messages.conversation_id and c.user_id = auth.uid()
    )
  ) with check (
    exists (
      select 1 from public.conversations c
      where c.id = messages.conversation_id and c.user_id = auth.uid()
    )
  );

-- ============================================================================
-- Storage buckets (privados). El backend sube y genera URLs firmadas.
-- ============================================================================
insert into storage.buckets (id, name, public)
values ('documents', 'documents', false)
on conflict (id) do nothing;

insert into storage.buckets (id, name, public)
values ('pages', 'pages', false)
on conflict (id) do nothing;

-- ============================================================================
-- Para marcar un administrador (ejecutar manualmente con el email correcto):
--   update public.profiles set is_admin = true where email = 'tu-email@gmail.com';
-- ============================================================================
