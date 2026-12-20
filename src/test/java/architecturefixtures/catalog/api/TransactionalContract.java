package architecturefixtures.catalog.api;

import jakarta.transaction.Transactional;

@Transactional
public interface TransactionalContract {
  void update();
}
