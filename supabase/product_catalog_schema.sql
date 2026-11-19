-- Product master data lives in Supabase. Git stores only this schema.

create extension if not exists pg_trgm;

create table if not exists public.product_catalog_items (
    sku text primary key,
    item_name text not null,
    brand text null,
    status text null,
    source_record jsonb not null default '{}'::jsonb,
    source_name text null,
    source_updated_at timestamptz null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists product_catalog_items_brand_idx
    on public.product_catalog_items (brand);
create index if not exists product_catalog_items_status_idx
    on public.product_catalog_items (status);
create index if not exists product_catalog_items_sku_trgm_idx
    on public.product_catalog_items using gin (sku gin_trgm_ops);

create table if not exists public.product_brand_aliases (
    alias_norm text not null,
    brand text not null,
    alias_raw text not null,
    priority integer not null default 100,
    is_active boolean not null default true,
    source_name text null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    primary key (alias_norm, brand)
);

create index if not exists product_brand_aliases_active_idx
    on public.product_brand_aliases (is_active, alias_norm, priority);

alter table public.product_catalog_items enable row level security;
alter table public.product_brand_aliases enable row level security;

-- The Streamlit backend reads these tables with its server-side Supabase
-- secret. Add authenticated-user policies only if a browser-side editor is
-- introduced later.
