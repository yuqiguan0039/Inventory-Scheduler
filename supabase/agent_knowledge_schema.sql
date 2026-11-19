-- Editable Agent knowledge/RAG storage for business rules.
-- Runtime code reads these tables; product-family rules are not hard-coded.

create extension if not exists pgcrypto;
create extension if not exists vector;

create table if not exists public.agent_knowledge_documents (
    id uuid primary key default gen_random_uuid(),
    slug text not null unique,
    title text not null,
    category text not null,
    content text not null,
    version integer not null default 1 check (version > 0),
    status text not null default 'active'
        check (status in ('draft', 'active', 'archived')),
    source text null,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.agent_knowledge_rules (
    id uuid primary key default gen_random_uuid(),
    document_id uuid not null
        references public.agent_knowledge_documents(id) on delete cascade,
    rule_type text not null,
    canonical_name text not null,
    aliases text[] not null default '{}',
    sku_prefixes text[] not null default '{}',
    rule_value jsonb not null default '{}'::jsonb,
    priority integer not null default 100,
    is_active boolean not null default true,
    notes text null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (rule_type, canonical_name)
);

create table if not exists public.agent_knowledge_chunks (
    id uuid primary key default gen_random_uuid(),
    document_id uuid not null
        references public.agent_knowledge_documents(id) on delete cascade,
    chunk_index integer not null check (chunk_index >= 0),
    content text not null,
    search_text tsvector generated always as (
        to_tsvector('simple', coalesce(content, ''))
    ) stored,
    -- text-embedding-3-small compatible. It remains null until the embedding
    -- pipeline is enabled; full-text retrieval works immediately.
    embedding vector(1536) null,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (document_id, chunk_index)
);

create index if not exists agent_knowledge_rules_active_idx
    on public.agent_knowledge_rules (rule_type, is_active, priority);
create index if not exists agent_knowledge_rules_sku_prefixes_idx
    on public.agent_knowledge_rules using gin (sku_prefixes);
create index if not exists agent_knowledge_chunks_search_idx
    on public.agent_knowledge_chunks using gin (search_text);

alter table public.agent_knowledge_documents enable row level security;
alter table public.agent_knowledge_rules enable row level security;
alter table public.agent_knowledge_chunks enable row level security;

-- The Streamlit backend uses its server-side Supabase secret and can access
-- these tables through RLS. Add authenticated-user policies before exposing
-- a browser-side editor.

insert into public.agent_knowledge_documents (
    slug,
    title,
    category,
    content,
    version,
    status,
    source,
    metadata
)
values (
    'allocation-product-families-v1',
    'Allocation product family rules',
    'sales_order_allocation',
    'These product families require a salesperson-confirmed warehouse and bypass normal automatic allocation. A shortage at the confirmed warehouse must be reported and acknowledged, but does not block Draft creation.',
    1,
    'active',
    'User-confirmed workflow, 2026-11-16',
    '{"rule_owner":"operations","catalog_checked":true,"product_family_count":19}'::jsonb
)
on conflict (slug) do update set
    title = excluded.title,
    category = excluded.category,
    content = excluded.content,
    version = excluded.version,
    status = excluded.status,
    source = excluded.source,
    metadata = excluded.metadata,
    updated_at = now();

with document as (
    select id
    from public.agent_knowledge_documents
    where slug = 'allocation-product-families-v1'
), rules(canonical_name, sku_prefix) as (
    values
        ('GEEK BAR PULSE_15000', 'GBP15K'),
        ('GEEK BAR PULSE X_25000', 'GBPX25'),
        ('GEEK BAR BURJ_80000', 'GBBR80'),
        ('GEEK BAR CLR_50000', 'GBCLR50'),
        ('GEEK BAR MATE KIT_60000', 'GBMK60'),
        ('GEEK BAR MATE POD_60000', 'GBMP60'),
        ('GEEK BAR MATE POD YN_60000', 'YNGBMP60'),
        ('GEEK BAR PULSE YN_15000', 'YNGBP15K'),
        ('GEEK BAR PULSE 2_25000', 'GBP225'),
        ('GEEK BAR PULSE 2 YN_25000', 'YNGBP225'),
        ('GEEK BAR PULSE X 2_50000', 'GBPX250'),
        ('GEEK BAR PULSE X 2 YN_50000', 'YNGBPX250'),
        ('GEEK BAR PULSE X YN_25000', 'YNGBPX25'),
        ('GEEK BAR PULSE X (PATRIOT EDITION)_25000', 'PEGBPX25'),
        ('GEEK BAR MATE PLUS KIT_70000', 'GBMPK70'),
        ('GEEK BAR MATE PLUS POD_70000', 'GBMPP70'),
        ('GEEK BAR MATE KIT YN_60000', 'YNGBMK60'),
        ('GEEK BAR BURJ YN_80000', 'YNGBBR80'),
        ('GEEK BAR CLR YN_50000', 'YNGBCLR50')
)
insert into public.agent_knowledge_rules (
    document_id,
    rule_type,
    canonical_name,
    sku_prefixes,
    rule_value,
    priority,
    is_active,
    notes
)
select
    document.id,
    'allocation_product_family',
    rules.canonical_name,
    array[rules.sku_prefix],
    jsonb_build_object(
        'allocation_mode', 'fixed_warehouse',
        'requires_warehouse_confirmation', true,
        'inventory_shortage_behavior', 'warn_and_allow_draft'
    ),
    100,
    true,
    case
        when rules.canonical_name = 'GEEK BAR PULSE X (PATRIOT EDITION)_25000'
        then 'User rule overrides Product Catalog CF.Allocate=Unallocate.'
        else 'Verified against Product Catalog.xlsx.'
    end
from document cross join rules
on conflict (rule_type, canonical_name) do update set
    document_id = excluded.document_id,
    sku_prefixes = excluded.sku_prefixes,
    rule_value = excluded.rule_value,
    priority = excluded.priority,
    is_active = excluded.is_active,
    notes = excluded.notes,
    updated_at = now();

with document as (
    select id
    from public.agent_knowledge_documents
    where slug = 'allocation-product-families-v1'
)
insert into public.agent_knowledge_chunks (
    document_id,
    chunk_index,
    content,
    metadata
)
select
    document.id,
    0,
    string_agg(
        rule.canonical_name || ' | SKU prefix: ' ||
        array_to_string(rule.sku_prefixes, ', ') ||
        ' | allocation mode: fixed warehouse',
        E'\n' order by rule.canonical_name
    ),
    '{"language":"en","rule_type":"allocation_product_family"}'::jsonb
from document
join public.agent_knowledge_rules rule
    on rule.document_id = document.id
where rule.rule_type = 'allocation_product_family'
group by document.id
on conflict (document_id, chunk_index) do update set
    content = excluded.content,
    metadata = excluded.metadata,
    updated_at = now();
