package architecturefixtures.account.internal;

import architecturefixtures.account.web.ApiOnlyController;

public class WebCoupled {
  Class<?> adapter() {
    return ApiOnlyController.class;
  }
}
