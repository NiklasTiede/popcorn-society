package architecturefixtures.account.internal;

public class OwnSql {
  String query() {
    return "update account set enabled = false where id = ?";
  }

  String message() {
    return "[{}] entries from rating with [{}] were retrieved.";
  }
}
