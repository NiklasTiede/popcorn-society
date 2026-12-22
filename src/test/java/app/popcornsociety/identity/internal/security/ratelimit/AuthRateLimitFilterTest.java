package app.popcornsociety.identity.internal.security.ratelimit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;

import app.popcornsociety.identity.internal.security.audit.SecurityAuditEvents;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

class AuthRateLimitFilterTest {
  private AuthRateLimitFilter filter;

  @BeforeEach
  void oneRequestPerRule() {
    var once = new RateLimitProperties.Rule();
    once.setCapacity(1);
    once.setRefillPeriod(Duration.ofHours(1));
    var properties = new RateLimitProperties();
    properties.setLogin(once);
    properties.setPasskeyLogin(once);
    properties.setRegistration(once);
    properties.setPasswordReset(once);
    properties.setOauth2Authorization(once);
    filter =
        new AuthRateLimitFilter(
            properties,
            new ClientIpResolver(),
            new SimpleMeterRegistry(),
            mock(SecurityAuditEvents.class));
  }

  @ParameterizedTest
  @CsvSource({
    "POST, /api/v1/auth/login, /api/v1/auth/%6Cogin",
    "POST, /api/v1/auth/login, /api/v1/%61uth/%6c%6f%67%69%6e",
    "POST, /login/webauthn, /login/web%61uthn",
    "POST, /api/v1/auth/registration, /api/v1/auth/re%67istration",
    "POST, /api/v1/auth/password-reset-requests, /api/v1/auth/password%2Dreset-requests",
    "POST, /api/v1/auth/password-resets, /api/v1/auth/password%2Dresets",
    "GET, /oauth2/authorization/google, /oauth2/%61uthorization/google"
  })
  void encodedPathsShareTheBudgetOfTheEndpointTheyReach(
      String method, String path, String encodedPath) throws Exception {
    assertThat(status(method, path)).isEqualTo(200);
    assertThat(status(method, encodedPath)).isEqualTo(429);
  }

  @Test
  void everyMethodThatStartsAnOauth2RedirectIsLimited() throws Exception {
    assertThat(status("GET", "/oauth2/authorization/google")).isEqualTo(200);
    assertThat(status("HEAD", "/oauth2/authorization/google")).isEqualTo(429);
  }

  @ParameterizedTest
  @CsvSource({
    "GET, /api/v1/auth/login",
    "POST, /api/v1/auth/logout",
    "POST, /api/v1/auth/login/other",
    "GET, /api/v1/movies/1"
  })
  void otherRequestsAreNotLimited(String method, String path) throws Exception {
    assertThat(status(method, path)).isEqualTo(200);
    assertThat(status(method, path)).isEqualTo(200);
  }

  private int status(String method, String path) throws Exception {
    var request = new MockHttpServletRequest(method, path);
    request.setRemoteAddr("203.0.113.20");
    var response = new MockHttpServletResponse();
    filter.doFilter(request, response, new MockFilterChain());
    return response.getStatus();
  }
}
