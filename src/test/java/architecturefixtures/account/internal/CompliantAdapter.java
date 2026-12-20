package architecturefixtures.account.internal;

import architecturefixtures.catalog.api.GoodApi;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public class CompliantAdapter {
  private final GoodApi catalog;

  public CompliantAdapter(GoodApi catalog) {
    this.catalog = catalog;
  }

  public String title() {
    return catalog.title();
  }
}
