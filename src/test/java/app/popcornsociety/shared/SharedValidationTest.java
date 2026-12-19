package app.popcornsociety.shared;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.popcornsociety.shared.error.BadRequestException;
import app.popcornsociety.shared.validation.Pagination;
import app.popcornsociety.shared.validation.ValidPasswordImpl;
import app.popcornsociety.shared.validation.ValidUsernameImpl;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class SharedValidationTest {

  private final ValidPasswordImpl passwordValidator = new ValidPasswordImpl();
  private final ValidUsernameImpl usernameValidator = new ValidUsernameImpl();

  @Test
  void pagination_acceptsPageAndSizeInsideBounds() {
    Pagination.validatePageNumberAndSize(0, 30);
  }

  @Test
  void pagination_acceptsMinimumSizeOnNonzeroPage() {
    Pagination.validatePageNumberAndSize(2, 1);
  }

  @Test
  void pagination_rejectsNegativePage() {
    assertThatThrownBy(() -> Pagination.validatePageNumberAndSize(-1, 10))
        .isInstanceOf(BadRequestException.class)
        .hasMessage("Page number cannot be less than zero.");
  }

  @ParameterizedTest
  @ValueSource(ints = {0, -1})
  void pagination_rejectsNonpositivePageSize(int size) {
    assertThatThrownBy(() -> Pagination.validatePageNumberAndSize(2, size))
        .isInstanceOf(BadRequestException.class)
        .hasMessage("Page size must be greater than zero.");
  }

  @Test
  void pagination_rejectsPageSizeAboveLimit() {
    assertThatThrownBy(() -> Pagination.validatePageNumberAndSize(0, 31))
        .isInstanceOf(BadRequestException.class)
        .hasMessage("Page size must not be greater than 30");
  }

  @Test
  void validPassword_requiresUpperLowerDigitSpecialAndLength() {
    assertThat(passwordValidator.isValid("Encrypted!Pa55worD", null)).isTrue();
    assertThat(passwordValidator.isValid("weak-password", null)).isFalse();
    assertThat(passwordValidator.isValid("MissingDigit!", null)).isFalse();
  }

  @Test
  void validUsername_allowsExpectedNamesAndRejectsMalformedNames() {
    assertThat(usernameValidator.isValid("test_user.42", null)).isTrue();
    assertThat(usernameValidator.isValid(null, null)).isTrue();
    assertThat(usernameValidator.isValid("_starts_with_separator", null)).isFalse();
    assertThat(usernameValidator.isValid("double__separator", null)).isFalse();
  }
}
