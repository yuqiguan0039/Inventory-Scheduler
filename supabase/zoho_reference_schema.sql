-- Editable Zoho Sales Order reference data sourced from SO_Template_for_use.xlsx.

create table if not exists public.zoho_delivery_methods (
    method_number integer primary key,
    name text not null unique,
    display_label text not null unique,
    available_to_sales boolean not null default true,
    is_active boolean not null default true,
    source_file text not null,
    source_row_number integer not null,
    updated_at timestamptz not null default now()
);

create table if not exists public.zoho_warehouses (
    warehouse_name text primary key,
    is_active boolean not null default true,
    source_file text not null,
    source_row_number integer not null,
    updated_at timestamptz not null default now()
);

create table if not exists public.zoho_price_lists (
    price_list_name text primary key,
    is_active boolean not null default true,
    source_file text not null,
    source_row_number integer not null,
    updated_at timestamptz not null default now()
);

create table if not exists public.zoho_salespersons (
    salesperson_name text primary key,
    is_active boolean not null default true,
    source_file text not null,
    source_row_number integer not null,
    updated_at timestamptz not null default now()
);

create table if not exists public.zoho_salesperson_aliases (
    alias_name text primary key,
    salesperson_name text references public.zoho_salespersons(salesperson_name)
        on update cascade on delete restrict,
    resolution_status text not null default 'unresolved'
        check (resolution_status in ('exact', 'confirmed', 'unresolved')),
    source text not null,
    updated_at timestamptz not null default now(),
    check (
        (resolution_status = 'unresolved' and salesperson_name is null)
        or (resolution_status in ('exact', 'confirmed') and salesperson_name is not null)
    )
);

alter table public.zoho_delivery_methods enable row level security;
alter table public.zoho_warehouses enable row level security;
alter table public.zoho_price_lists enable row level security;
alter table public.zoho_salespersons enable row level security;
alter table public.zoho_salesperson_aliases enable row level security;

comment on table public.zoho_salesperson_aliases is
    'Editable mapping from raw customer-owner names to approved Sales Person values.';

