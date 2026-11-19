-- Phase 1: provider-neutral mock/Zoho Books sales-order draft storage.
-- Review in Supabase SQL Editor before running. This file is not auto-applied.

create extension if not exists pgcrypto;

create table if not exists public.erp_order_groups (
    id uuid primary key default gen_random_uuid(),
    source_case_id uuid null,
    customer_id text not null,
    customer_name text not null,
    reference_number text null,
    order_date date not null,
    salesperson_name text not null,
    delivery_method text not null,
    shipment_date date not null,
    notes text null,
    status text not null default 'draft_prepared',
    prepared_by text null,
    approved_by text null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.erp_sales_order_drafts (
    id uuid primary key default gen_random_uuid(),
    order_group_id uuid not null references public.erp_order_groups(id) on delete cascade,
    provider text not null,
    organization_id text not null,
    warehouse text not null,
    location_id text not null,
    customer_id text not null,
    customer_name text not null,
    reference_number text null,
    order_date date not null,
    salesperson_name text not null,
    delivery_method text not null,
    shipment_date date not null,
    notes text null,
    currency_code text not null default 'USD',
    pricebook_id text null,
    payment_terms integer null,
    payment_terms_label text null,
    status text not null default 'draft_prepared',
    subtotal numeric(18, 2) not null default 0,
    tax_total numeric(18, 2) not null default 0,
    total numeric(18, 2) not null default 0,
    idempotency_key text not null unique,
    external_salesorder_id text null,
    external_salesorder_number text null,
    payload_snapshot jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.erp_sales_order_draft_items (
    id uuid primary key default gen_random_uuid(),
    draft_id uuid not null references public.erp_sales_order_drafts(id) on delete cascade,
    line_number integer not null,
    internal_sku text not null,
    external_item_id text not null,
    quantity numeric(18, 4) not null check (quantity > 0),
    rate numeric(18, 4) not null check (rate > 0),
    tax_rate numeric(9, 4) not null default 0,
    line_total numeric(18, 2) not null,
    created_at timestamptz not null default now(),
    unique (draft_id, line_number)
);

create table if not exists public.erp_sales_order_events (
    id bigint generated always as identity primary key,
    draft_id uuid not null references public.erp_sales_order_drafts(id) on delete cascade,
    event_type text not null,
    event_data jsonb not null default '{}'::jsonb,
    actor text null,
    created_at timestamptz not null default now()
);

create index if not exists erp_order_groups_reference_idx
    on public.erp_order_groups (customer_id, reference_number);
create index if not exists erp_sales_order_drafts_group_idx
    on public.erp_sales_order_drafts (order_group_id);
create index if not exists erp_sales_order_events_draft_idx
    on public.erp_sales_order_events (draft_id, created_at);

alter table public.erp_order_groups enable row level security;
alter table public.erp_sales_order_drafts enable row level security;
alter table public.erp_sales_order_draft_items enable row level security;
alter table public.erp_sales_order_events enable row level security;

-- Keep the migration safe to re-run against an early Phase 1 schema.
alter table public.erp_order_groups
    add column if not exists salesperson_name text,
    add column if not exists delivery_method text,
    add column if not exists shipment_date date,
    add column if not exists notes text;
alter table public.erp_sales_order_drafts
    add column if not exists salesperson_name text,
    add column if not exists delivery_method text,
    add column if not exists shipment_date date,
    add column if not exists notes text;

-- The current app uses a server-side Supabase secret/service key, which bypasses
-- RLS. Add least-privilege authenticated-user policies before exposing these
-- tables directly to browser clients.
