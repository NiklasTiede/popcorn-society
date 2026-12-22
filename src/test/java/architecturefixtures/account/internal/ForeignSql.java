package architecturefixtures.account.internal;

/** SQL only a constant pool scan can attribute to a module. */
public class ForeignSql {
  String joined() {
    return """
        select a.id
        from account a
        join rating r on r.account_id = a.id
        """;
  }

  String assembled(String filter) {
    return "delete from watched_movie where " + filter;
  }
}
