package architecturefixtures.account.web;

import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TransactionalController {
  @Transactional
  public void update() {}
}
