package app.popcornsociety.catalog.internal.persistence;

import static org.assertj.core.api.Assertions.*;

import app.popcornsociety.catalog.api.MovieGenre;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

class MovieGenreConverterImplTest {
  private final MovieGenreConverterImpl converter = new MovieGenreConverterImpl();

  @Test
  void storesNullAndEmptyGenreSetsAsNull() {
    assertThat(converter.convertToDatabaseColumn(null)).isNull();
    assertThat(converter.convertToDatabaseColumn(Set.of())).isNull();
  }

  @Test
  void readsNullAndZeroAsEmptyGenreSets() {
    assertThat(converter.convertToEntityAttribute(null)).isEmpty();
    assertThat(converter.convertToEntityAttribute(0L)).isEmpty();
  }

  @ParameterizedTest
  @EnumSource(MovieGenre.class)
  void roundTripsEachGenreIndividually(MovieGenre genre) {
    Long stored = converter.convertToDatabaseColumn(Set.of(genre));

    assertThat(converter.convertToEntityAttribute(stored)).containsExactly(genre);
  }

  @Test
  void roundTripsMixedGenresIncludingLowestAndHighestIds() {
    Set<MovieGenre> genres = Set.of(MovieGenre.HORROR, MovieGenre.DRAMA, MovieGenre.SHORT);

    Long stored = converter.convertToDatabaseColumn(genres);

    assertThat(converter.convertToEntityAttribute(stored))
        .containsExactlyInAnyOrderElementsOf(genres);
  }

  @Test
  void ignoresUnknownHighBitWhilePreservingKnownGenres() {
    long unknownBit = 1L << 60;
    long knownBits = MovieGenre.HORROR.getId() | MovieGenre.SHORT.getId();

    assertThat(converter.convertToEntityAttribute(unknownBit)).isEmpty();
    assertThat(converter.convertToEntityAttribute(knownBits | unknownBit))
        .containsExactlyInAnyOrder(MovieGenre.HORROR, MovieGenre.SHORT);
  }
}
