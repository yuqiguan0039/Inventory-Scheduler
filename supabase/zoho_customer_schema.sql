-- Structured Zoho customer and salesperson lookup data.
-- Only active customers can be stored in this table.

create extension if not exists pg_trgm;

create table if not exists public.zoho_customers (
    customer_id text primary key,
    entity text,
    display_name text not null,
    company_name text,
    payment_terms text,
    status text not null check (lower(status) = 'active'),
    customer_sub_type text,
    created_time timestamptz,
    customer_owner_name text,
    salesperson_name text references public.zoho_salespersons(salesperson_name)
        on update cascade on delete restrict,
    tobacco_license text,
    license_expiry_date date,
    license_state text,
    customer_category text,
    ein text,
    last_modified_time timestamptz,
    shipping_country text,
    shipping_state text,
    shipping_city text,
    shipping_address text,
    shipping_zip text,
    billing_country text,
    billing_state text,
    billing_city text,
    billing_address text,
    billing_zip text,
    price_list_name text,
    credit_limit numeric,
    phone text,
    mobile text,
    source_file text not null,
    source_row_number integer not null check (source_row_number >= 2),
    imported_at timestamptz not null default now(),
    raw_record jsonb not null default '{}'::jsonb
);

create index if not exists zoho_customers_display_name_trgm_idx
    on public.zoho_customers using gin (display_name gin_trgm_ops);
create index if not exists zoho_customers_company_name_trgm_idx
    on public.zoho_customers using gin (company_name gin_trgm_ops);
create index if not exists zoho_customers_customer_owner_name_trgm_idx
    on public.zoho_customers using gin (customer_owner_name gin_trgm_ops);
create index if not exists zoho_customers_salesperson_name_idx
    on public.zoho_customers (salesperson_name);
create index if not exists zoho_customers_active_lookup_idx
    on public.zoho_customers (status, entity, price_list_name);

alter table public.zoho_customers enable row level security;

comment on table public.zoho_customers is
    'Zoho Books customer directory used by the draft sales-order agent. Active customers only.';
comment on column public.zoho_customers.customer_owner_name is
    'Raw Customer Owner Name from the Zoho customer export.';
comment on column public.zoho_customers.salesperson_name is
    'Approved Sales Person linked to zoho_salespersons; null until resolved.';

