package architecturefixtures.account.web;

import architecturefixtures.catalog.api.GoodApi;
import org.springframework.web.bind.annotation.RestController;

@RestController
public record ApiOnlyController(GoodApi catalog) {}
