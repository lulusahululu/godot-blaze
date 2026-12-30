//! Which tools a client is shown, and how it reaches the others.
//!
//! A client reads the whole tool list at the start of every session, so by default it holds only
//! the everyday tools ([`CORE`]) and two that open the rest: [`FIND`] describes any tool and
//! [`CALL`] runs it. Every tool also stays callable by its own name.

use super::{ToolManager, feedback, registry, tool};
use crate::config::ToolSet;
use crate::protocol::{Tool, ToolResult};
use serde_json::{Value, json};

pub(super) const FIND: &str = "godot_find_tools";
pub(super) const CALL: &str = "godot_call_tool";

/// The tools listed by default: look at a scene, change it, script it, run it, read what happened.
const CORE: &[&str] = &[
    "godot_get_project_info",
    "godot_run_project",
    "godot_stop_project",
    "godot_get_scene_tree",
    "godot_add_node",
    "godot_remove_node",
    "godot_get_node_properties",
    "godot_set_node_properties",
    "godot_open_scene",
    "godot_save_scene",
    "godot_create_script",
    "godot_validate_script",
    "godot_create_scene",
    "godot_attach_script",
    "godot_connect_signal",
    "godot_read_script",
    "godot_edit_script",
    "godot_run_output",
    "godot_game_tree",
    "godot_game_get",
];

/// The two tools of this module; `others` are the names a client does not see in the list.
pub(super) fn tools(others: &[&str]) -> Vec<Tool> {
    let short: Vec<&str> = others
        .iter()
        .map(|name| name.strip_prefix("godot_").unwrap_or(name))
        .collect();
    vec![
        tool(
            FIND,
            &format!(
                "Describe tools that are not in this list; run them with {CALL}. Names, each after godot_: {}.",
                short.join(", ")
            ),
            json!({
                "names": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Full names; returns each description and inputSchema."
                },
                "query": {
                    "type": "string",
                    "description": "Words to look for in names and descriptions; returns the matches, best first."
                }
            }),
            &[],
        )
        .read_only(),
        tool(
            CALL,
            &format!("Run a tool that is not in this list. Read its inputSchema with {FIND} first."),
            json!({
                "name": {"type": "string", "description": "Full tool name, e.g. godot_game_input."},
                "arguments": {"type": "object", "description": "The tool's own arguments."}
            }),
            &["name"],
        )
        .destructive(),
    ]
}

pub(super) fn is_core(name: &str) -> bool {
    CORE.contains(&name)
}

/// Whether `tools/list` shows the tool.
pub(super) fn is_listed(name: &str, set: ToolSet) -> bool {
    let opener = name == FIND || name == CALL;
    match set {
        // The feedback tools exist only when the person switched them on.
        ToolSet::Core => opener || is_core(name) || feedback::TOOLS.contains(&name),
        ToolSet::Full => !opener,
    }
}

/// The tool and arguments a [`CALL`] names.
pub(super) fn target(args: &Value) -> Result<(String, Value), ToolResult> {
    let refuse = |problem: String| {
        ToolResult::error(
            format!("Invalid arguments for {CALL}: {problem}"),
            &["Look the tool up with godot_find_tools, then pass its name and arguments"],
        )
    };
    let Some(fields) = args.as_object() else {
        return Err(refuse("expected an object".into()));
    };
    if let Some(key) = fields
        .keys()
        .find(|key| *key != "name" && *key != "arguments")
    {
        return Err(refuse(format!(
            "unknown parameter '{key}'; the tool's own parameters go inside arguments"
        )));
    }
    let Some(name) = fields.get("name").and_then(Value::as_str) else {
        return Err(refuse("name must be a string".into()));
    };
    if name == CALL {
        return Err(refuse(format!("{CALL} cannot run itself")));
    }
    if !ToolManager::has_tool(name) {
        return Err(refuse(format!("no tool is named '{name}'")));
    }
    match fields.get("arguments") {
        None | Some(Value::Null) => Ok((name.to_string(), json!({}))),
        Some(arguments) if arguments.is_object() => Ok((name.to_string(), arguments.clone())),
        Some(_) => Err(refuse("arguments must be an object".into())),
    }
}

/// Answers [`FIND`]: whole tools by name, or one line for each tool that matches the query.
pub(super) fn find(args: &Value) -> ToolResult {
    let tools = || {
        registry()
            .tools
            .iter()
            .filter(|tool| tool.name != FIND && tool.name != CALL)
    };
    if let Some(names) = args.get("names").and_then(Value::as_array)
        && !names.is_empty()
    {
        let asked: Vec<&str> = names.iter().filter_map(Value::as_str).collect();
        let found: Vec<&Tool> = tools()
            .filter(|tool| asked.contains(&tool.name.as_str()))
            .collect();
        let unknown: Vec<&str> = asked
            .into_iter()
            .filter(|name| !found.iter().any(|tool| tool.name == *name))
            .collect();
        if found.is_empty() {
            return ToolResult::error(
                format!("No tool is named {}", unknown.join(", ")),
                &["Pass full names such as godot_game_input, or search with query"],
            );
        }
        let mut answer = json!({ "tools": found });
        if !unknown.is_empty() {
            answer["unknown"] = json!(unknown);
        }
        return ToolResult::json(&answer);
    }

    let query = args
        .get("query")
        .and_then(Value::as_str)
        .unwrap_or_default()
        .to_lowercase();
    let words: Vec<&str> = query
        .split(|c: char| !c.is_alphanumeric())
        .filter(|word| !word.is_empty())
        .collect();
    // A word in the name says more about a tool than one in its description.
    let mut matches: Vec<(usize, &Tool)> = tools()
        .map(|tool| {
            let description = tool.description.to_lowercase();
            let score = words
                .iter()
                .map(|word| {
                    3 * usize::from(tool.name.contains(word))
                        + usize::from(description.contains(word))
                })
                .sum();
            (score, tool)
        })
        .filter(|(score, _)| words.is_empty() || *score > 0)
        .collect();
    if matches.is_empty() {
        return ToolResult::error(
            format!("No tool matches '{query}'"),
            &["Try other words, or call godot_find_tools without arguments to list every tool"],
        );
    }
    matches.sort_by_key(|(score, _)| std::cmp::Reverse(*score));
    if !words.is_empty() {
        matches.truncate(12);
    }
    let lines: Vec<Value> = matches
        .iter()
        .map(|(_, tool)| {
            let first = tool.description.split(". ").next().unwrap_or_default();
            json!({ "name": tool.name, "description": first.trim_end_matches('.') })
        })
        .collect();
    ToolResult::json(&json!({ "tools": lines }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_core_name_is_a_tool() {
        for name in CORE {
            assert!(ToolManager::has_tool(name), "{name}");
        }
    }
}
