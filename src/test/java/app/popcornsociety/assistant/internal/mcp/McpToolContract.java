package app.popcornsociety.assistant.internal.mcp;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Canonical form of the MCP tools for the file that the Java and Python suites both check. */
final class McpToolContract {
  static final Path FILE = Path.of("agent", "contracts", "java-mcp-tools.json");
  private static final ObjectMapper JSON =
      new ObjectMapper().enable(SerializationFeature.INDENT_OUTPUT);

  private McpToolContract() {}

  static String fromToolsList(String response) throws JsonProcessingException {
    List<JsonNode> tools = new ArrayList<>();
    for (JsonNode tool : JSON.readTree(response).path("result").path("tools")) {
      ObjectNode contract = JSON.createObjectNode();
      for (String field : List.of("name", "annotations", "inputSchema", "outputSchema")) {
        contract.set(field, canonical(tool.path(field)));
      }
      tools.add(contract);
    }
    tools.sort(Comparator.comparing(tool -> tool.path("name").asText()));
    return JSON.writeValueAsString(tools) + "\n";
  }

  /** Sorts members and drops prose, so rewording a description is not a contract change. */
  private static JsonNode canonical(JsonNode node) {
    if (node instanceof ArrayNode array) {
      List<JsonNode> items = new ArrayList<>();
      array.forEach(item -> items.add(canonical(item)));
      items.sort(Comparator.comparing(JsonNode::toString));
      return JSON.createArrayNode().addAll(items);
    }
    if (node instanceof ObjectNode object) {
      Map<String, JsonNode> members = new TreeMap<>();
      for (Map.Entry<String, JsonNode> member : object.properties()) {
        boolean prose = member.getKey().equals("description") && member.getValue().isTextual();
        if (!prose) {
          members.put(member.getKey(), canonical(member.getValue()));
        }
      }
      ObjectNode sorted = JSON.createObjectNode();
      members.forEach(sorted::set);
      return sorted;
    }
    return node;
  }
}
