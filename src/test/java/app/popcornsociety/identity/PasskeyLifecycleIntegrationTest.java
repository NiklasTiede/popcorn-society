package app.popcornsociety.identity;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.popcornsociety.account.api.AccountIdentity;
import app.popcornsociety.account.api.AccountIdentityService;
import app.popcornsociety.identity.api.AuthenticationService;
import app.popcornsociety.identity.api.PasswordResetRequest;
import app.popcornsociety.identity.internal.TokenHasher;
import app.popcornsociety.identity.internal.persistence.VerificationToken;
import app.popcornsociety.identity.internal.persistence.VerificationTokenRepository;
import app.popcornsociety.identity.internal.persistence.VerificationTypeEnum;
import app.popcornsociety.identity.internal.security.oauth2.SocialUserPrincipal;
import app.popcornsociety.shared.security.UserPrincipal;
import app.popcornsociety.support.BaseContainers;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.test.web.servlet.MockMvc;

/** A passkey must never outlive the account, or the recovery, it was registered for. */
@AutoConfigureMockMvc
class PasskeyLifecycleIntegrationTest extends BaseContainers {
  @Autowired private MockMvc mvc;
  @Autowired private JdbcTemplate jdbc;
  @Autowired private AccountIdentityService accounts;
  @Autowired private AuthenticationService authentication;
  @Autowired private VerificationTokenRepository tokens;
  @Autowired private TokenHasher hasher;

  @Test
  void deletedAccountsPasskeyCannotReachALaterAccountWithTheSameUsername() throws Exception {
    var previousOwner = account(username());
    String entityId = passkey(previousOwner.username(), "previous-owner");
    String unrelatedEntityId = passkey(account(username()).username(), "unrelated");

    mvc.perform(
            delete("/api/v1/accounts/" + previousOwner.username())
                .with(user(principal(previousOwner)))
                .with(csrf()))
        .andExpect(status().isNoContent());

    assertThat(entities(entityId)).isZero();
    assertThat(credentials(entityId)).isZero();
    assertThat(credentials(unrelatedEntityId)).isEqualTo(1);

    var nextOwner = account(previousOwner.username());
    assertThat(nextOwner.id()).isNotEqualTo(previousOwner.id());
    mvc.perform(get("/api/v1/accounts/me/passkeys").with(user(principal(nextOwner))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$").isEmpty());
  }

  @Test
  void passwordResetRevokesEveryPasskeyOfThatAccountOnly() {
    var account = account(username());
    String entityId = passkey(account.username(), "first");
    credential(entityId, "second");
    String unrelatedEntityId = passkey(account(username()).username(), "unrelated");

    authentication.saveNewPassword(
        new PasswordResetRequest(resetToken(account.id()), "Replacement!Pa55word"));

    assertThat(entities(entityId)).isZero();
    assertThat(credentials(entityId)).isZero();
    assertThat(credentials(unrelatedEntityId)).isEqualTo(1);
    assertThat(
            jdbc.queryForList(
                """
                select details ->> 'credentialId' from security_audit_event
                where account_id = ? and event_type = 'PASSKEY_DELETED'
                """,
                String.class,
                account.id()))
        .containsExactlyInAnyOrder(
            credentialId(entityId, "first"), credentialId(entityId, "second"));
  }

  @Test
  void anUnfinishedRegistrationCannotStoreAPasskeyAfterItsAccountIsGone() {
    assertThatThrownBy(() -> credential("missing-entity", "late"))
        .isInstanceOf(DataIntegrityViolationException.class);
    assertThatThrownBy(() -> passkey(username(), "without-account"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void socialAccountsRegisterPasskeysUnderTheirUsernameInsteadOfTheProviderId() throws Exception {
    var account = accounts.createSocialAccount(username(), username() + "@example.com");
    var social =
        SocialUserPrincipal.from(
            principal(account),
            new DefaultOAuth2User(
                List.of(new SimpleGrantedAuthority("ROLE_USER")),
                Map.of("sub", "provider-user-id"),
                "sub"));

    mvc.perform(
            post("/webauthn/register/options")
                .with(
                    authentication(
                        new OAuth2AuthenticationToken(social, social.getAuthorities(), "google")))
                .with(csrf()))
        .andExpect(status().isOk());

    assertThat(
            jdbc.queryForObject(
                "select count(*) from user_entities where name = ?",
                Integer.class,
                account.username()))
        .isEqualTo(1);
  }

  private static String username() {
    return "passkey_" + UUID.randomUUID().toString().replace("-", "").substring(0, 12);
  }

  private AccountIdentity account(String username) {
    return accounts.createAccountForIdentity(
        username, UUID.randomUUID() + "@example.com", "unused-hash", true);
  }

  private static UserPrincipal principal(AccountIdentity account) {
    return new UserPrincipal(
        account.id(),
        null,
        null,
        account.username(),
        account.email(),
        "",
        false,
        true,
        List.of(new SimpleGrantedAuthority("ROLE_USER")));
  }

  private String passkey(String username, String label) {
    String entityId = encode(UUID.randomUUID().toString());
    jdbc.update(
        "insert into user_entities(id, name, display_name) values (?, ?, ?)",
        entityId,
        username,
        username);
    credential(entityId, label);
    return entityId;
  }

  private void credential(String entityId, String label) {
    jdbc.update(
        """
        insert into user_credentials(
          credential_id, user_entity_user_id, public_key, signature_count, uv_initialized,
          backup_eligible, public_key_credential_type, backup_state, created, last_used, label)
        values (?, ?, ?, 0, true, false, 'public-key', false, now(), now(), ?)
        """,
        credentialId(entityId, label),
        entityId,
        new byte[] {1, 2, 3},
        label);
  }

  private static String credentialId(String entityId, String label) {
    return encode(entityId + label);
  }

  private String resetToken(Long accountId) {
    String raw = hasher.newRawToken();
    var token =
        new VerificationToken(
            VerificationTypeEnum.PASSWORD_RESET,
            hasher.hash(raw),
            Instant.now().plusSeconds(600),
            accountId);
    token.setConfirmedAtInUtc(Instant.now());
    tokens.save(token);
    return raw;
  }

  private Integer entities(String entityId) {
    return jdbc.queryForObject(
        "select count(*) from user_entities where id = ?", Integer.class, entityId);
  }

  private Integer credentials(String entityId) {
    return jdbc.queryForObject(
        "select count(*) from user_credentials where user_entity_user_id = ?",
        Integer.class,
        entityId);
  }

  private static String encode(String value) {
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(value.getBytes(StandardCharsets.UTF_8));
  }
}
