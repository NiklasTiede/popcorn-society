package app.popcornsociety;

import static org.assertj.core.api.Assertions.assertThat;

import app.popcornsociety.architecture.BackendArchitectureRules;
import app.popcornsociety.architecture.BackendArchitectureRules.WebAccess;
import app.popcornsociety.catalog.internal.search.index.MovieSearchReindexAlreadyRunningException;
import app.popcornsociety.catalog.internal.search.index.MovieSearchReindexJobs;
import app.popcornsociety.catalog.web.SearchController;
import app.popcornsociety.identity.internal.security.SessionConciergeDelegation;
import app.popcornsociety.identity.internal.security.webauthn.PasskeyManagementService;
import app.popcornsociety.identity.web.ConciergeDelegationController;
import app.popcornsociety.identity.web.PasskeyManagementController;
import app.popcornsociety.media.internal.MediaService;
import app.popcornsociety.media.web.FileStorageController;
import app.popcornsociety.shared.internal.observability.FrontendTelemetryMetrics;
import app.popcornsociety.shared.web.FrontendTelemetryController;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Stream;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestFactory;
import org.springframework.modulith.NamedInterface;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModulithArchitectureTest {
  private static final String ROOT = "app.popcornsociety";
  // See docs/agents/backend-architecture.md for the reason behind each local web dependency.
  private static final Set<WebAccess> LOCAL_WEB_ACCESS =
      Set.of(
          new WebAccess(SearchController.class, MovieSearchReindexJobs.class),
          new WebAccess(SearchController.class, MovieSearchReindexAlreadyRunningException.class),
          new WebAccess(ConciergeDelegationController.class, SessionConciergeDelegation.class),
          new WebAccess(PasskeyManagementController.class, PasskeyManagementService.class),
          new WebAccess(FileStorageController.class, MediaService.class),
          new WebAccess(FrontendTelemetryController.class, FrontendTelemetryMetrics.class));
  // Existing tangles inside a module. Shrink this set; do not extend it to silence a new cycle.
  private static final Set<Set<String>> KNOWN_PACKAGE_CYCLES =
      Set.of(
          Set.of(
              ROOT + ".catalog.internal.search.index",
              ROOT + ".catalog.internal.search.projection"),
          Set.of(
              ROOT + ".identity.internal.security.audit",
              ROOT + ".identity.internal.security.ratelimit"),
          Set.of(
              ROOT + ".identity.internal.security",
              ROOT + ".identity.internal.security.oauth2",
              ROOT + ".identity.internal.security.webauthn"));
  private static final Set<String> EXPECTED_MODULES =
      Set.of(
          "account",
          "assistant",
          "catalog",
          "engagement",
          "identity",
          "media",
          "notification",
          "recommendation",
          "shared");
  private static final JavaClasses CLASSES =
      new ClassFileImporter()
          .withImportOption(ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
          .importPackages(ROOT);

  @Test
  void verifiesApplicationModules() {
    ApplicationModules.of(Application.class).verify();
  }

  @Test
  void detectsExpectedApplicationModules() {
    assertThat(
            ApplicationModules.of(Application.class).stream()
                .map(ApplicationModule::getIdentifier)
                .map(Object::toString))
        .containsExactlyInAnyOrderElementsOf(EXPECTED_MODULES);
    assertThat(CLASSES).isNotEmpty();
  }

  @TestFactory
  Stream<DynamicTest> semanticArchitectureRules() {
    return new BackendArchitectureRules(ROOT, LOCAL_WEB_ACCESS)
        .all().stream()
            .map(rule -> DynamicTest.dynamicTest(rule.getDescription(), () -> rule.check(CLASSES)));
  }

  @Test
  void modulesGainNoPackageCycles() {
    assertThat(new BackendArchitectureRules(ROOT, LOCAL_WEB_ACCESS).packageCycles(CLASSES))
        .as("Break a new cycle. Remove a resolved one from KNOWN_PACKAGE_CYCLES")
        .isEqualTo(KNOWN_PACKAGE_CYCLES);
  }

  @Test
  void retireUnusedWebExceptions() {
    for (var edge : LOCAL_WEB_ACCESS) {
      assertThat(CLASSES.get(edge.adapter()).getDirectDependenciesFromSelf())
          .as("Remove unused web exception %s", edge)
          .anyMatch(
              dependency -> dependency.getTargetClass().isEquivalentTo(edge.implementation()));
    }
  }

  @Test
  void applicationModulesDeclareClosedDependencies() throws Exception {
    String[] unrestricted =
        (String[])
            org.springframework.modulith.ApplicationModule.class
                .getMethod("allowedDependencies")
                .getDefaultValue();
    for (String module : EXPECTED_MODULES) {
      assertThat(dependencies(module))
          .as(module)
          .doesNotContainAnyElementsOf(Arrays.asList(unrestricted));
    }
  }

  @Test
  void apiPackagesAreNamedInterfaces() throws Exception {
    var packages =
        CLASSES.stream()
            .map(type -> type.getPackageName())
            .filter(name -> name.endsWith(".api"))
            .distinct()
            .toList();
    assertThat(packages).isNotEmpty();
    for (String name : packages) {
      var annotation =
          Class.forName(name + ".package-info").getPackage().getAnnotation(NamedInterface.class);
      assertThat(annotation).as(name).isNotNull();
      assertThat(annotation.value()).as(name).contains("api");
    }
  }

  @Test
  void consumersUseNarrowNamedInterfaces() throws Exception {
    assertThat(dependencies("assistant"))
        .contains("catalog::assistant")
        .doesNotContain("catalog::api");
    assertThat(dependencies("engagement"))
        .contains("catalog::reference", "catalog::ratings")
        .doesNotContain("catalog::api");
    assertThat(dependencies("media")).contains("catalog::media").doesNotContain("catalog::api");
    assertThat(dependencies("recommendation"))
        .contains("catalog::recommendation")
        .doesNotContain("catalog::api");
    assertThat(dependencies("account"))
        .contains("engagement::profile", "engagement::lifecycle")
        .doesNotContain("engagement::api");
    assertThat(dependencies("notification")).containsExactly("identity::events");
    assertThat(dependencies("media")).contains("account::media").doesNotContain("account::api");
    assertThat(dependencies("identity"))
        .contains("account::identity")
        .doesNotContain("account::api");
    assertThat(dependencies("identity"))
        .noneMatch(dependency -> dependency.startsWith("notification"));
  }

  @Test
  void registrationAndUploadContractsKeepTheirOwnership() {
    assertThat(
            CLASSES.stream()
                .filter(type -> type.getSimpleName().equals("RegistrationRequest"))
                .map(type -> type.getPackageName()))
        .containsExactly(ROOT + ".identity.api");
    assertThat(
            CLASSES.stream()
                .filter(type -> type.getSimpleName().equals("MediaService"))
                .map(type -> type.getPackageName()))
        .containsExactly(ROOT + ".media.internal");
  }

  private String[] dependencies(String module) throws ClassNotFoundException {
    var annotation =
        Class.forName(ROOT + "." + module + ".package-info")
            .getPackage()
            .getAnnotation(org.springframework.modulith.ApplicationModule.class);
    assertThat(annotation).as(module).isNotNull();
    return annotation.allowedDependencies();
  }
}
