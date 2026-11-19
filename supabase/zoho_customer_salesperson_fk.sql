-- Migrate the raw customer-owner field and link approved values to Sales Person.

do $$
begin
    if exists (
        select 1 from information_schema.columns
        where table_schema = 'public'
          and table_name = 'zoho_customers'
          and column_name = 'salesperson_name'
    ) and not exists (
        select 1 from information_schema.columns
        where table_schema = 'public'
          and table_name = 'zoho_customers'
          and column_name = 'customer_owner_name'
    ) then
        alter table public.zoho_customers
            rename column salesperson_name to customer_owner_name;
    end if;
end $$;

alter table public.zoho_customers
    add column if not exists salesperson_name text;

update public.zoho_customers customer
set salesperson_name = alias.salesperson_name
from public.zoho_salesperson_aliases alias
where customer.customer_owner_name = alias.alias_name
  and alias.resolution_status in ('exact', 'confirmed')
  and alias.salesperson_name is not null
  and customer.salesperson_name is distinct from alias.salesperson_name;

do $$
begin
    if not exists (
        select 1 from pg_constraint
        where conname = 'zoho_customers_salesperson_name_fkey'
          and conrelid = 'public.zoho_customers'::regclass
    ) then
        alter table public.zoho_customers
            add constraint zoho_customers_salesperson_name_fkey
            foreign key (salesperson_name)
            references public.zoho_salespersons(salesperson_name)
            on update cascade on delete restrict;
    end if;
end $$;

drop index if exists public.zoho_customers_salesperson_name_trgm_idx;
create index if not exists zoho_customers_customer_owner_name_trgm_idx
    on public.zoho_customers using gin (customer_owner_name gin_trgm_ops);
create index if not exists zoho_customers_salesperson_name_idx
    on public.zoho_customers (salesperson_name);

comment on column public.zoho_customers.customer_owner_name is
    'Raw Customer Owner Name from the Zoho customer export.';
comment on column public.zoho_customers.salesperson_name is
    'Approved Sales Person linked to zoho_salespersons; null until resolved.';
