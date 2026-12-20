package architecturefixtures.account.web;

import architecturefixtures.account.internal.CompliantAdapter;
import org.springframework.web.bind.annotation.RestController;

@RestController
public record InternalController(CompliantAdapter adapter) {}
