package app.popcornsociety.engagement;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.verify;

import app.popcornsociety.catalog.api.MovieRatingAggregateService;
import app.popcornsociety.catalog.api.MovieReferenceService;
import app.popcornsociety.engagement.api.AssistantRatings;
import app.popcornsociety.engagement.api.AssistantWatchlist;
import app.popcornsociety.support.ModulePostgresSupport;
import jakarta.persistence.EntityManager;
import java.math.BigDecimal;
import java.sql.SQLException;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest(
    webEnvironment = org.springframework.boot.test.context.SpringBootTest.WebEnvironment.NONE)
@Sql("/sql/test-data.sql")
@Transactional
class EngagementSqlOwnershipIntegrationTest extends ModulePostgresSupport {
  @Autowired private AssistantRatings ratings;
  @Autowired private AssistantWatchlist watchlist;
  @Autowired private EntityManager entityManager;
  @Autowired private JdbcTemplate jdbc;
  @MockitoBean private MovieReferenceService movies;
  @MockitoBean private MovieRatingAggregateService aggregates;

  @BeforeEach
  void restrictConnectionToEngagementTables() {
    // Seed as the fixture owner first. Role creation and grants roll back with the test.
    jdbc.execute("create role engagement_test_writer nologin");
    jdbc.execute(
        "grant select, insert, update, delete on rating, watched_movie to engagement_test_writer");
    jdbc.execute("grant select, insert on engagement_action_receipt to engagement_test_writer");
    jdbc.execute("set local role engagement_test_writer");
    assertThat(jdbc.queryForObject("select current_user", String.class))
        .isEqualTo("engagement_test_writer");
    assertThat(entityManager.createNativeQuery("select current_user").getSingleResult())
        .isEqualTo("engagement_test_writer");
  }

  @Test
  void personalActionsAndReplaysUseOnlyEngagementTables() {
    var rate = UUID.randomUUID();
    var save = UUID.randomUUID();
    var score = new BigDecimal("8.5");
    var rating = ratings.rate(2L, 1L, score, rate);
    var saved = watchlist.add(2L, 1L, save);
    entityManager.flush();
    entityManager.clear();

    assertThat(rating.changed()).isTrue();
    assertThat(saved.created()).isTrue();
    assertThat(
            jdbc.queryForObject(
                "select rating from rating where account_id = 2 and movie_id = 1",
                BigDecimal.class))
        .isEqualByComparingTo(score);
    assertThat(
            jdbc.queryForObject(
                "select count(*) from watched_movie where account_id = 2 and movie_id = 1",
                Integer.class))
        .isOne();
    assertThat(ratings.rate(2L, 1L, score, rate)).isEqualTo(rating);
    assertThat(watchlist.add(2L, 1L, save)).isEqualTo(saved);
    verify(movies, atLeastOnce()).findMovieById(1L);
    verify(aggregates).applyRatingAggregateDelta(1L, score, 1);

    assertThat(ratings.remove(2L, 1L, UUID.randomUUID()).changed()).isTrue();
    assertThat(watchlist.remove(2L, 1L, UUID.randomUUID()).changed()).isTrue();
    entityManager.flush();
    assertThat(
            jdbc.queryForObject(
                "select count(*) from rating where account_id = 2 and movie_id = 1", Integer.class))
        .isZero();
    assertThat(
            jdbc.queryForObject(
                "select count(*) from watched_movie where account_id = 2 and movie_id = 1",
                Integer.class))
        .isZero();
    verify(aggregates).applyRatingAggregateDelta(1L, score.negate(), -1);
  }

  @ParameterizedTest
  @ValueSource(
      strings = {
        "select id from account where false",
        "update movie set rating_count = rating_count where false"
      })
  void directAccessToAccountOrCatalogIsDenied(String sql) {
    assertThatThrownBy(() -> jdbc.execute(sql))
        .rootCause()
        .isInstanceOfSatisfying(
            SQLException.class, error -> assertThat(error.getSQLState()).isEqualTo("42501"));
  }
}
