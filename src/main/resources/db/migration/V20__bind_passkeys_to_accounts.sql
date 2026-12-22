-- Spring Security resolves a passkey to an account by username only. Without these constraints a
-- passkey survives account deletion and signs in to whichever account registers that name next.
lock table account, user_entities, user_credentials in share row exclusive mode;

-- Keep only passkeys registered during the lifetime of the account that owns the name today.
-- Older ones belong to a previous holder. "created" has no zone: the backend containers run in UTC.
delete from user_credentials c
where not exists (
    select 1
    from user_entities e
    join account a on a.username = e.name
    where e.id = c.user_entity_user_id
      and c.created at time zone 'UTC' >= a.created_at_in_utc
);

delete from user_entities e
where not exists (select 1 from account a where a.username = e.name);

create index idx_user_entities_name on user_entities(name);
create index idx_user_credentials_user_entity_user_id on user_credentials(user_entity_user_id);

alter table user_entities
    add constraint user_entities_account_username_fk
    foreign key (name) references account(username) on update cascade on delete cascade;

alter table user_credentials
    add constraint user_credentials_user_entity_fk
    foreign key (user_entity_user_id) references user_entities(id) on delete cascade;
