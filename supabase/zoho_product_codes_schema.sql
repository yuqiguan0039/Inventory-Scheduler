-- Zoho export mapping formerly stored in SO_Template_for_use.xlsx.

create table if not exists public.zoho_product_codes (
    sku text primary key,
    item_name text null,
    brand text null,
    product_code text not null,
    is_active boolean not null default true,
    source_name text null,
    source_updated_at timestamptz null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists zoho_product_codes_active_idx
    on public.zoho_product_codes (is_active, sku);

alter table public.zoho_product_codes enable row level security;

-- Access is server-side through the Streamlit Supabase secret. Add an
-- authenticated-user policy only if a browser-side editor is introduced.
