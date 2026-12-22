package app.popcornsociety.architecture;

import static org.assertj.core.api.Assertions.assertThat;

import architecturefixtures.account.internal.ForeignSql;
import architecturefixtures.account.internal.OwnSql;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Stream;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.stereotype.Controller;

@Tag("architecture")
class BackendOwnershipGuideTest {
  private static final String ROOT = "app.popcornsociety";

  /** Reviewed SQL on a table of another owner. Explain the reason beside each entry. */
  private static final Set<ForeignTable> REVIEWED_FOREIGN_TABLES =
      Set.of(
          // Read-only. Concierge delegations carry the internal session key instead of the login
          // cookie, and Spring Session does not expose that key through its API.
          new ForeignTable(
              ROOT + ".identity.internal.security.SessionReferences", "spring_session"));

  private static final BackendArchitectureRules RULES =
      new BackendArchitectureRules(ROOT, Set.of());
  private static final BackendOwnershipGuide GUIDE = new BackendOwnershipGuide();
  private static final JavaClasses CLASSES =
      new ClassFileImporter()
          .withImportOption(ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
          .importPackages(ROOT);

  record ForeignTable(String type, String table) {}

  @Test
  void everyTableHasOneDocumentedOwner() throws IOException {
    Set<String> tables = new TreeSet<>(BackendOwnershipGuide.tablesAfter(migrations()));
    tables.add("flyway_schema_history");
    assertThat(GUIDE.tableOwners().keySet())
        .as("Tables under SQL ownership in docs/agents/backend-architecture.md")
        .isEqualTo(tables);
  }

  @Test
  void modulesUseOnlyTheirOwnTables() {
    Map<String, String> owners = GUIDE.tableOwners();
    Set<ForeignTable> foreign = new HashSet<>();
    for (JavaClass type : CLASSES) {
      for (String table : tables(type, owners.keySet())) {
        if (!RULES.module(type).equals(owners.get(table))) {
          foreign.add(new ForeignTable(type.getName(), table));
        }
      }
    }
    assertThat(foreign)
        .as("Call the owner's named interface instead of its table. Remove unused exceptions")
        .isEqualTo(REVIEWED_FOREIGN_TABLES);
  }

  @Test
  void transactionInventoryMatchesTheCode() {
    Set<String> types = new TreeSet<>();
    for (JavaClass type : CLASSES) {
      if (type.getDirectDependenciesFromSelf().stream()
          .anyMatch(edge -> BackendArchitectureRules.controlsTransactions(edge.getTargetClass()))) {
        types.add(RULES.module(type) + "." + outermost(type).getSimpleName());
      }
    }
    assertThat(GUIDE.transactionalTypes())
        .as("Types under Transaction ownership in docs/agents/backend-architecture.md")
        .isEqualTo(types);
  }

  @Test
  void controllerInventoryMatchesTheCode() {
    Set<String> controllers = new TreeSet<>();
    for (JavaClass type : CLASSES) {
      if (type.isAnnotatedWith(Controller.class) || type.isMetaAnnotatedWith(Controller.class)) {
        controllers.add(type.getSimpleName());
      }
    }
    assertThat(GUIDE.controllers())
        .as("Controllers under HTTP adapters in docs/agents/backend-architecture.md")
        .isEqualTo(controllers);
  }

  @Test
  void findsForeignTablesInCompiledSqlButNotInMessages() {
    Set<String> known = Set.of("account", "rating", "watched_movie");
    var fixtures = new ClassFileImporter().importClasses(ForeignSql.class, OwnSql.class);
    assertThat(tables(fixtures.get(ForeignSql.class), known))
        .containsExactly("account", "rating", "watched_movie");
    assertThat(tables(fixtures.get(OwnSql.class), known)).containsExactly("account");
  }

  @Test
  void replaysCreatedRenamedAndDroppedTables() {
    assertThat(
            BackendOwnershipGuide.tablesAfter(
                List.of(
                    "create table if not exists first_draft (id bigint);\ncreate table gone (id int);",
                    "-- create table comment_only (id int);\nalter table first_draft rename to kept;",
                    "alter table kept rename column id to key;\ndrop table if exists gone;")))
        .containsExactly("kept");
  }

  private static Set<String> tables(JavaClass type, Set<String> known) {
    Set<String> tables = new TreeSet<>();
    try (InputStream bytes = type.getSource().orElseThrow().getUri().toURL().openStream()) {
      tables.addAll(BackendOwnershipGuide.referencedTables(bytes.readAllBytes(), known));
    } catch (IOException e) {
      throw new UncheckedIOException(e);
    }
    if (type.isAnnotatedWith(Entity.class)) {
      String declared =
          type.tryGetAnnotationOfType(Table.class)
              .map(Table::name)
              .filter(n -> !n.isEmpty())
              .orElse("");
      tables.add(declared.isEmpty() ? snakeCase(type.getSimpleName()) : declared);
    }
    return tables;
  }

  private static String snakeCase(String name) {
    return name.replaceAll("([a-z0-9])([A-Z])", "$1_$2").toLowerCase(Locale.ROOT);
  }

  private static JavaClass outermost(JavaClass type) {
    JavaClass current = type;
    while (current.getEnclosingClass().isPresent()) {
      current = current.getEnclosingClass().get();
    }
    return current;
  }

  private static List<String> migrations() throws IOException {
    List<String> scripts = new ArrayList<>();
    Stream<Resource> ordered =
        Stream.of(
                new PathMatchingResourcePatternResolver()
                    .getResources("classpath:db/migration/V*__*.sql"))
            .sorted(Comparator.comparingInt(BackendOwnershipGuideTest::version));
    for (Resource script : ordered.toList()) {
      scripts.add(script.getContentAsString(StandardCharsets.UTF_8));
    }
    return scripts;
  }

  private static int version(Resource script) {
    String name = Objects.requireNonNull(script.getFilename());
    return Integer.parseInt(name.substring(1, name.indexOf("__")));
  }
}
