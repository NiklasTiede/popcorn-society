package architecturefixtures.account.web;

import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.RestController;

@RestController
public record ProgrammaticController(TransactionTemplate transactions) {}
