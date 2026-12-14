-- NEXUS Vault cloud schema
-- Apply with the Supabase SQL editor or Supabase CLI migrations.
-- The application uploads client-encrypted blobs only. This database never
-- receives the master password, derived file key, or plaintext filename.

create extension if not exists pgcrypto;

create table if not exists public.nexus_vaults (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    encrypted_name text not null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint nexus_vaults_id_owner_unique unique (id, owner_id),
    constraint nexus_vaults_encrypted_name_nonempty check (length(encrypted_name) between 1 and 16384)
);

create table if not exists public.nexus_vault_objects (
    id uuid primary key default gen_random_uuid(),
    owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    vault_id uuid not null,
    storage_path text not null,
    encrypted_filename text not null,
    ciphertext_size bigint not null,
    ciphertext_sha256 text not null,
    created_at timestamptz not null default now(),
    constraint nexus_vault_objects_vault_owner_fk
        foreign key (vault_id, owner_id)
        references public.nexus_vaults(id, owner_id)
        on delete cascade,
    constraint nexus_vault_objects_path_unique unique (storage_path),
    constraint nexus_vault_objects_size_positive check (ciphertext_size > 0),
    constraint nexus_vault_objects_filename_nonempty check (length(encrypted_filename) between 1 and 16384),
    constraint nexus_vault_objects_sha256 check (ciphertext_sha256 ~ '^[0-9a-f]{64}$'),
    constraint nexus_vault_objects_path_shape check (
        storage_path = owner_id::text || '/' || vault_id::text || '/' || id::text || '.nxv'
    )
);

create index if not exists nexus_vaults_owner_created_idx
    on public.nexus_vaults(owner_id, created_at desc);
create index if not exists nexus_vault_objects_owner_vault_created_idx
    on public.nexus_vault_objects(owner_id, vault_id, created_at desc);

alter table public.nexus_vaults enable row level security;
alter table public.nexus_vault_objects enable row level security;

revoke all on public.nexus_vaults from anon, authenticated;
revoke all on public.nexus_vault_objects from anon, authenticated;
grant select, insert, delete on public.nexus_vaults to authenticated;
grant select, insert, delete on public.nexus_vault_objects to authenticated;

drop policy if exists "nexus_vaults_select_own" on public.nexus_vaults;
create policy "nexus_vaults_select_own"
    on public.nexus_vaults for select to authenticated
    using (owner_id = (select auth.uid()));

drop policy if exists "nexus_vaults_insert_own" on public.nexus_vaults;
create policy "nexus_vaults_insert_own"
    on public.nexus_vaults for insert to authenticated
    with check (owner_id = (select auth.uid()));

drop policy if exists "nexus_vaults_delete_own" on public.nexus_vaults;
create policy "nexus_vaults_delete_own"
    on public.nexus_vaults for delete to authenticated
    using (owner_id = (select auth.uid()));

drop policy if exists "nexus_objects_select_own" on public.nexus_vault_objects;
create policy "nexus_objects_select_own"
    on public.nexus_vault_objects for select to authenticated
    using (
        owner_id = (select auth.uid())
        and exists (
            select 1 from public.nexus_vaults v
            where v.id = nexus_vault_objects.vault_id
              and v.owner_id = (select auth.uid())
        )
    );

drop policy if exists "nexus_objects_insert_own" on public.nexus_vault_objects;
create policy "nexus_objects_insert_own"
    on public.nexus_vault_objects for insert to authenticated
    with check (
        owner_id = (select auth.uid())
        and exists (
            select 1 from public.nexus_vaults v
            where v.id = nexus_vault_objects.vault_id
              and v.owner_id = (select auth.uid())
        )
    );

drop policy if exists "nexus_objects_delete_own" on public.nexus_vault_objects;
create policy "nexus_objects_delete_own"
    on public.nexus_vault_objects for delete to authenticated
    using (owner_id = (select auth.uid()));

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('nexus-vault-ciphertext', 'nexus-vault-ciphertext', false, 5368709120, array['application/octet-stream'])
on conflict (id) do update
set public = false,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "nexus_storage_select_own" on storage.objects;
create policy "nexus_storage_select_own"
    on storage.objects for select to authenticated
    using (
        bucket_id = 'nexus-vault-ciphertext'
        and (storage.foldername(name))[1] = (select auth.uid())::text
    );

drop policy if exists "nexus_storage_insert_own" on storage.objects;
create policy "nexus_storage_insert_own"
    on storage.objects for insert to authenticated
    with check (
        bucket_id = 'nexus-vault-ciphertext'
        and (storage.foldername(name))[1] = (select auth.uid())::text
    );

drop policy if exists "nexus_storage_delete_own" on storage.objects;
create policy "nexus_storage_delete_own"
    on storage.objects for delete to authenticated
    using (
        bucket_id = 'nexus-vault-ciphertext'
        and (storage.foldername(name))[1] = (select auth.uid())::text
    );

comment on table public.nexus_vaults is
    'NEXUS cloud vault metadata. encrypted_name is client-encrypted; never store plaintext names.';
comment on table public.nexus_vault_objects is
    'NEXUS encrypted object index. Ciphertext only; encrypted_filename is client-encrypted.';
