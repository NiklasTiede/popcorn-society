package app.popcornsociety;

import app.popcornsociety.support.TestEmbeddingConfiguration;
import org.springframework.boot.SpringApplication;

/** Run the isolated browser suite with real persistence and deterministic search vectors. */
class E2eApplication {

  static void main(String[] args) {
    SpringApplication.from(Application::main).with(TestEmbeddingConfiguration.class).run(args);
  }
}
