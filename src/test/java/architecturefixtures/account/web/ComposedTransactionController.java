package architecturefixtures.account.web;

import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ComposedTransactionController {
  @Retention(RetentionPolicy.RUNTIME)
  @Transactional
  @interface Write {}

  @Write
  public void update() {}
}
