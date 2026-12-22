package app.popcornsociety.identity;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Properties;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Tag("integration")
@Testcontainers
class PasskeyOwnershipMigrationIntegrationTest {
  @Container
  private static final PostgreSQLContainer DATABASE = new PostgreSQLContainer("postgres:18");

  @Test
  void upgradeKeepsOnlyPasskeysRegisteredByTheCurrentAccountHolder() {
    String schema = "passkey_upgrade";
    var source =
        new DriverManagerDataSource(
            DATABASE.getJdbcUrl(), DATABASE.getUsername(), DATABASE.getPassword());
    var properties = new Properties();
    properties.setProperty("currentSchema", schema);
    source.setConnectionProperties(properties);
    var flyway = Flyway.configure().dataSource(source).schemas(schema).defaultSchema(schema);
    flyway.target("19").load().migrate();
    var jdbc = new JdbcTemplate(source);
    jdbc.update(
        """
        insert into account(id, username, email, locked, enabled, created_at_in_utc) values
        (1, 'reused', 'reused@example.com', false, true, '2026-06-01T12:00:00Z'),
        (2, 'untouched', 'untouched@example.com', false, true, '2026-06-01T12:00:00Z')
        """);
    jdbc.update(
        """
        insert into user_entities(id, name) values
        ('reused-entity', 'reused'), ('untouched-entity', 'untouched'),
        ('deleted-entity', 'deleted_account')
        """);
    credential(jdbc, "previous-holder", "reused-entity", "2026-06-01T11:59:59");
    credential(jdbc, "current-holder", "reused-entity", "2026-06-01T12:00:01");
    credential(jdbc, "untouched", "untouched-entity", "2026-07-01T00:00:00");
    credential(jdbc, "deleted-account", "deleted-entity", "2026-07-01T00:00:00");
    credential(jdbc, "without-entity", "missing-entity", "2026-07-01T00:00:00");

    flyway.target("20").load().migrate();

    assertThat(
            jdbc.queryForList(
                "select credential_id from user_credentials order by credential_id", String.class))
        .containsExactly("current-holder", "untouched");
    assertThat(jdbc.queryForList("select id from user_entities order by id", String.class))
        .containsExactly("reused-entity", "untouched-entity");

    jdbc.update("delete from account where username = 'reused'");
    assertThat(jdbc.queryForList("select credential_id from user_credentials", String.class))
        .containsExactly("untouched");
  }

  private static void credential(JdbcTemplate jdbc, String id, String entityId, String created) {
    jdbc.update(
        """
        insert into user_credentials(
          credential_id, user_entity_user_id, public_key, backup_eligible, backup_state, created,
          label)
        values (?, ?, ?, false, false, cast(? as timestamp), ?)
        """,
        id,
        entityId,
        new byte[] {1},
        created,
        id);
  }
}
