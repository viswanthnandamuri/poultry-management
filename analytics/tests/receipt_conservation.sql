select org_id, farm_id, source_id from {{ source('ops','receipt') }}
left join {{ source('ops','allocation') }} using (org_id, farm_id, source_id)
group by org_id, farm_id, source_id, amount_paise having sum(applied_paise) is distinct from amount_paise
union all
select org_id, farm_id, invoice_id from {{ source('ops','invoice') }}
join {{ source('ops','allocation') }} using (org_id, farm_id, invoice_id)
group by org_id, farm_id, invoice_id, total_paise having sum(applied_paise) > total_paise
