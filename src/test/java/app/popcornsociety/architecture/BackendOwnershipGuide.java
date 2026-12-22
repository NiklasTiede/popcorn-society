package app.popcornsociety.architecture;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.constantpool.Utf8Entry;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.MatchResult;
import java.util.regex.Pattern;

/**
 * Reads the ownership tables that coding agents use from docs/agents/backend-architecture.md, so
 * the guide is the policy and cannot drift from the code.
 */
final class BackendOwnershipGuide {
  private static final Path GUIDE = Path.of("docs", "agents", "backend-architecture.md");
  private static final Pattern IDENTIFIER = Pattern.compile("`(\\w+)`");
  // The shape of a statement, not a single verb: log messages also say "ratings from account".
  private static final Pattern STATEMENT =
      Pattern.compile(
          "(?is)\\bselect\\b.*\\bfrom\\b|\\binsert\\s+into\\b|\\bupdate\\b.*\\bset\\b"
              + "|\\bdelete\\s+from\\b|\\bmerge\\s+into\\b|\\b(?:lock|truncate)\\s+table\\b");
  private static final Pattern TABLE_REFERENCE =
      Pattern.compile("(?i)\\b(?:from|join|into|update|using|table|truncate)\\s+\"?(\\w+)\"?");
  private static final Pattern TABLE_CHANGE =
      Pattern.compile(
          "(?i)\\b(create|drop|alter)\\s+table\\s+(?:if\\s+(?:not\\s+)?exists\\s+)?\"?(\\w+)\"?"
              + "(?:\\s+rename\\s+to\\s+\"?(\\w+)\"?)?");

  private final String guide;

  BackendOwnershipGuide() {
    try {
      guide = Files.readString(GUIDE);
    } catch (IOException e) {
      throw new UncheckedIOException(e);
    }
  }

  /** Lower-case table name to lower-case module name. */
  Map<String, String> tableOwners() {
    Map<String, String> owners = new TreeMap<>();
    identifiersByRow("SQL ownership", 1)
        .forEach(
            (owner, tables) ->
                tables.forEach(
                    table -> {
                      String previous = owners.put(table, owner.toLowerCase(Locale.ROOT));
                      if (previous != null) {
                        throw new IllegalStateException(table + " has more than one owner");
                      }
                    }));
    return owners;
  }

  Set<String> transactionalTypes() {
    Set<String> types = new TreeSet<>();
    identifiersByRow("Transaction ownership", 1)
        .forEach(
            (module, names) ->
                names.forEach(name -> types.add(module.toLowerCase(Locale.ROOT) + "." + name)));
    return types;
  }

  Set<String> controllers() {
    Set<String> names = new TreeSet<>();
    identifiersByRow("HTTP adapters", 0).values().forEach(names::addAll);
    return names;
  }

  private Map<String, List<String>> identifiersByRow(String section, int column) {
    Map<String, List<String>> rows = new TreeMap<>();
    String body = guide.split("\n## " + section + "\n", 2)[1].split("\n## ", 2)[0];
    for (String line : body.lines().filter(row -> row.startsWith("| ")).skip(2).toList()) {
      String[] cells = line.substring(2).split(" \\| ", -1);
      rows.put(
          cells[0].strip(),
          IDENTIFIER.matcher(cells[column]).results().map(match -> match.group(1)).toList());
    }
    if (rows.isEmpty()) {
      throw new IllegalStateException("No table found under " + section);
    }
    return rows;
  }

  /** Replays table creation, renames and removal. Pass the scripts in version order. */
  static Set<String> tablesAfter(List<String> migrations) {
    Set<String> tables = new TreeSet<>();
    for (String migration : migrations) {
      String sql = migration.replaceAll("--[^\n]*", "");
      for (MatchResult change : TABLE_CHANGE.matcher(sql).results().toList()) {
        String table = change.group(2).toLowerCase(Locale.ROOT);
        switch (change.group(1).toLowerCase(Locale.ROOT)) {
          case "create" -> tables.add(table);
          case "drop" -> tables.remove(table);
          default -> {
            if (change.group(3) != null) {
              tables.remove(table);
              tables.add(change.group(3).toLowerCase(Locale.ROOT));
            }
          }
        }
      }
    }
    return tables;
  }

  /**
   * Known tables named by SQL in a compiled class. The constant pool holds literals, text blocks,
   * annotation values and concatenation recipes. SQL assembled from separate fragments at runtime
   * still needs an integration test with a restricted role.
   */
  static Set<String> referencedTables(byte[] classFile, Set<String> knownTables) {
    Set<String> tables = new TreeSet<>();
    for (var entry : ClassFile.of().parse(classFile).constantPool()) {
      if (entry instanceof Utf8Entry text && STATEMENT.matcher(text.stringValue()).find()) {
        TABLE_REFERENCE
            .matcher(text.stringValue())
            .results()
            .map(match -> match.group(1).toLowerCase(Locale.ROOT))
            .filter(knownTables::contains)
            .forEach(tables::add);
      }
    }
    return tables;
  }
}
