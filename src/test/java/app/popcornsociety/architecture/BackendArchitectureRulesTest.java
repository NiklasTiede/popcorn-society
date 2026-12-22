package app.popcornsociety.architecture;

import static org.assertj.core.api.Assertions.assertThat;

import app.popcornsociety.architecture.BackendArchitectureRules.WebAccess;
import architecturefixtures.account.internal.CompliantAdapter;
import architecturefixtures.account.internal.MisplacedController;
import architecturefixtures.account.web.ApiOnlyController;
import architecturefixtures.account.web.InternalController;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import java.util.Set;
import java.util.stream.Stream;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

@Tag("architecture")
class BackendArchitectureRulesTest {
  private static final String ROOT = "architecturefixtures";
  private static final BackendArchitectureRules RULES =
      new BackendArchitectureRules(ROOT, Set.of());

  @ParameterizedTest
  @MethodSource("violations")
  void rejectsCompiledViolations(ArchRule expected, Class<?> fixture) {
    var classes = new ClassFileImporter().importClasses(fixture);
    // A rule omitted from all() would never run against production code.
    assertThat(RULES.all())
        .filteredOn(rule -> rule.getDescription().equals(expected.getDescription()))
        .as("Registered architecture rule for %s", expected.getDescription())
        .singleElement()
        .satisfies(
            rule -> {
              var result = rule.evaluate(classes);
              assertThat(result.hasViolation()).as(rule.getDescription()).isTrue();
              assertThat(result.getFailureReport().toString()).contains(fixture.getName());
            });
  }

  static Stream<Arguments> violations() throws ClassNotFoundException {
    return Stream.of(
        Arguments.of(
            RULES.moduleInternals(),
            architecturefixtures.account.internal.IllegalForeignAccess.class),
        Arguments.of(
            RULES.adapterBoundaries(), architecturefixtures.account.web.SqlController.class),
        Arguments.of(
            RULES.adapterBoundaries(), architecturefixtures.catalog.api.HttpContract.class),
        Arguments.of(
            RULES.adapterBoundaries(), architecturefixtures.catalog.api.ClientContract.class),
        Arguments.of(
            RULES.adapterBoundaries(), architecturefixtures.catalog.api.DatabaseContract.class),
        Arguments.of(RULES.publicContracts(), architecturefixtures.catalog.api.LeakyApi.class),
        Arguments.of(
            RULES.webPersistence(), architecturefixtures.account.web.RepositoryController.class),
        Arguments.of(RULES.controllerPlacement(), MisplacedController.class),
        Arguments.of(RULES.webContracts(), InternalController.class),
        Arguments.of(
            RULES.internalIndependence(), architecturefixtures.account.internal.WebCoupled.class),
        Arguments.of(
            RULES.layerPlacement(), architecturefixtures.catalog.service.StrayService.class),
        Arguments.of(
            RULES.transactionBoundaries(),
            architecturefixtures.account.web.TransactionalController.class),
        Arguments.of(
            RULES.transactionBoundaries(),
            architecturefixtures.account.web.ComposedTransactionController.class),
        Arguments.of(
            RULES.transactionBoundaries(),
            architecturefixtures.account.web.ProgrammaticController.class),
        Arguments.of(
            RULES.transactionBoundaries(),
            architecturefixtures.catalog.api.TransactionalContract.class),
        Arguments.of(
            RULES.sharedIndependence(), architecturefixtures.shared.internal.DomainCoupled.class),
        Arguments.of(
            RULES.identityNotificationSeparation(),
            architecturefixtures.identity.internal.MailCoupled.class),
        Arguments.of(
            RULES.persistenceEncapsulation(), architecturefixtures.catalog.api.ExposedEntity.class),
        Arguments.of(RULES.internalExports(), architecturefixtures.catalog.internal.Export.class),
        Arguments.of(
            RULES.internalExports(),
            Class.forName("architecturefixtures.catalog.internal.exports.package-info")),
        Arguments.of(
            RULES.durableListeners(),
            architecturefixtures.notification.internal.VolatileListener.class),
        Arguments.of(
            RULES.durableListeners(),
            architecturefixtures.notification.internal.MetaVolatileListener.class),
        Arguments.of(
            RULES.domainNames(), architecturefixtures.account.internal.AccountServiceImpl.class));
  }

  @Test
  void exceptionsMustMatchBothEndsOfALocalWebDependency() {
    var classes =
        new ClassFileImporter().importClasses(InternalController.class, CompliantAdapter.class);
    var exact = new WebAccess(InternalController.class, CompliantAdapter.class);
    var approved = new BackendArchitectureRules(ROOT, Set.of(exact));
    approved.all().forEach(rule -> rule.check(classes));

    var unrelated =
        Set.of(
            new WebAccess(InternalController.class, MisplacedController.class),
            new WebAccess(ApiOnlyController.class, CompliantAdapter.class));
    var rule = new BackendArchitectureRules(ROOT, unrelated).webContracts();
    assertThat(rule.evaluate(classes).hasViolation()).isTrue();
  }

  @Test
  void reportsMutuallyDependentPackagesOfOneModule() {
    var ledger = architecturefixtures.account.internal.ledger.Ledger.class;
    var report = architecturefixtures.account.internal.report.Report.class;
    assertThat(RULES.packageCycles(new ClassFileImporter().importClasses(ledger, report)))
        .containsExactly(Set.of(ledger.getPackageName(), report.getPackageName()));
    assertThat(RULES.packageCycles(new ClassFileImporter().importClasses(ledger))).isEmpty();
  }

  @Test
  void acceptsPublicContractsAndTechnicalSharedTypes() {
    var classes =
        new ClassFileImporter()
            .importClasses(
                architecturefixtures.catalog.api.GoodApi.class,
                CompliantAdapter.class,
                ApiOnlyController.class,
                architecturefixtures.shared.internal.TechnicalUtility.class);
    RULES.all().forEach(rule -> rule.check(classes));
  }
}
