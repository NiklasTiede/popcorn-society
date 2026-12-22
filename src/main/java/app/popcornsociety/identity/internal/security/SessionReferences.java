package app.popcornsociety.identity.internal.security;

import java.util.Optional;
import org.springframework.jdbc.core.JdbcOperations;
import org.springframework.stereotype.Component;

/**
 * Names a stored login session without revealing its session ID.
 *
 * <p>The session ID is the login cookie, so it must never leave the backend in another credential.
 * Spring Session also keeps an internal primary key per session. That key is stable, disappears
 * with the session and is not accepted as a cookie.
 */
@Component
public class SessionReferences {
  private final JdbcOperations jdbc;

  public SessionReferences(JdbcOperations jdbc) {
    this.jdbc = jdbc;
  }

  public Optional<String> referenceFor(String sessionId) {
    return jdbc
        .queryForList(
            "select primary_id from spring_session where session_id = cast(? as bpchar)",
            String.class,
            sessionId)
        .stream()
        .findFirst();
  }

  public Optional<String> sessionIdFor(String reference) {
    return jdbc
        .queryForList(
            "select session_id from spring_session where primary_id = cast(? as bpchar)",
            String.class,
            reference)
        .stream()
        .findFirst();
  }
}
