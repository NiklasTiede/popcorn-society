package app.popcornsociety.recommendation.internal.home;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.popcornsociety.shared.error.BadRequestException;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class HomeFeedCursorTest {

  @ParameterizedTest
  @ValueSource(ints = {0, 12, Integer.MAX_VALUE})
  void cursor_roundTripsTheContinuationOffset(int offset) {
    assertThat(HomeFeedCursor.decode(HomeFeedCursor.encode(offset))).isEqualTo(offset);
  }

  @Test
  void cursor_defaultsMissingValueToTheFirstPage() {
    assertThat(HomeFeedCursor.decode(null)).isZero();
    assertThat(HomeFeedCursor.decode("")).isZero();
    assertThat(HomeFeedCursor.decode(" \t ")).isZero();
  }

  @ParameterizedTest
  @ValueSource(strings = {"home-v2:12", "home-v1:-1", "home-v1:abc", "home-v1:2147483648"})
  void cursor_rejectsInvalidPayloads(String payload) {
    String cursor =
        Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(payload.getBytes(StandardCharsets.UTF_8));

    assertThatThrownBy(() -> HomeFeedCursor.decode(cursor)).isInstanceOf(BadRequestException.class);
  }

  @Test
  void cursor_rejectsMalformedValues() {
    assertThatThrownBy(() -> HomeFeedCursor.decode("not-a-cursor"))
        .isInstanceOf(BadRequestException.class);
  }
}
