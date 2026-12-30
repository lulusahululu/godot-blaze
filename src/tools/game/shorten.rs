//! Shorter answers for the two running-game tools that can fill a conversation: the live tree and
//! the list of the debugger's warnings and errors. Only what repeats something else in the answer
//! or says nothing is left out.

use serde_json::{Map, Value, json};
use std::collections::BTreeMap;

/// The nodes an unfiltered tree lists when the caller names no `max_nodes`. A search keeps the
/// runtime's own default: whoever filters wants the matches.
const OVERVIEW_NODES: u64 = 60;

pub(super) fn limit_tree(params: &mut Value) {
    let given = |key: &str| {
        params
            .get(key)
            .is_some_and(|value| !value.is_null() && value.as_str() != Some(""))
    };
    if !["max_nodes", "name", "class", "group", "text"]
        .iter()
        .any(|key| given(key))
        && let Some(params) = params.as_object_mut()
    {
        params.insert("max_nodes".into(), json!(OVERVIEW_NODES));
    }
}

/// Leaves out of each node its name when the path ends with it, empty text and script, and
/// `visible` when true; rounds positions to a thousandth.
pub(super) fn tree(value: &mut Value) {
    if let Some(nodes) = value.get_mut("nodes").and_then(Value::as_array_mut) {
        for node in nodes.iter_mut().filter_map(Value::as_object_mut) {
            shorten_node(node);
        }
    }
    if value.get("truncated").and_then(Value::as_bool) == Some(true) {
        value["hint"] = json!(
            "The list stops at its limit. Narrow with root, depth, name, class, group or text, or raise max_nodes."
        );
    }
}

fn shorten_node(node: &mut Map<String, Value>) {
    let named_by_path = match (
        node.get("path").and_then(Value::as_str),
        node.get("name").and_then(Value::as_str),
    ) {
        (Some(path), Some(name)) => path.rsplit('/').next() == Some(name),
        _ => false,
    };
    if named_by_path {
        node.remove("name");
    }
    for key in ["text", "script"] {
        if node.get(key).and_then(Value::as_str) == Some("") {
            node.remove(key);
        }
    }
    if node.get("visible") == Some(&Value::Bool(true)) {
        node.remove("visible");
    }
    if let Some(position) = node.get_mut("position").and_then(Value::as_array_mut) {
        for number in position {
            if let Some(exact) = number.as_f64() {
                *number = json!((exact * 1000.0).round() / 1000.0);
            }
        }
    }
}

/// Leaves out a stack that only repeats the group's own place. With level `all`, the GDScript
/// analyzer's warnings are counted by code instead of listed: they say nothing about the run and
/// a project can have hundreds, which would bury the errors. Level `warning` lists them.
pub(super) fn debugger_errors(kept: &mut Value, level: &str) {
    let Some(groups) = kept.get_mut("groups").and_then(Value::as_array_mut) else {
        return;
    };
    let mut codes: BTreeMap<String, u64> = BTreeMap::new();
    if level == "all" {
        groups.retain(|group| match analyzer_code(group) {
            Some(code) => {
                *codes.entry(code.to_string()).or_default() +=
                    group.get("count").and_then(Value::as_u64).unwrap_or(1);
                false
            }
            None => true,
        });
    }
    for group in groups.iter_mut().filter_map(Value::as_object_mut) {
        if only_repeats_the_place(group) {
            group.remove("stack");
        }
    }
    if codes.is_empty() {
        return;
    }
    let more = if kept.get("omitted_groups").is_some() {
        " The list was cut, so read the errors with level \"error\"."
    } else {
        ""
    };
    kept["analyzer_warnings"] = json!({
        "by_code": codes,
        "hint": format!("Counted, not listed: pass level \"warning\" for files and lines.{more}"),
    });
}

/// The code of a warning the GDScript analyzer sent while it loaded a script, such as
/// `UNUSED_VARIABLE`. Any other warning, `push_warning` included, has another function.
fn analyzer_code(group: &Value) -> Option<&str> {
    let text = |key: &str| group.get(key).and_then(Value::as_str);
    if text("level") != Some("warning") || text("function") != Some("GDScript::reload") {
        return None;
    }
    let (code, _) = text("text")?.split_once(':')?;
    let is_code = !code.is_empty() && code.chars().all(|c| c.is_ascii_uppercase() || c == '_');
    is_code.then_some(code)
}

fn only_repeats_the_place(group: &Map<String, Value>) -> bool {
    let Some([only]) = group
        .get("stack")
        .and_then(Value::as_array)
        .map(Vec::as_slice)
    else {
        return false;
    };
    let text = |key: &str| group.get(key).and_then(Value::as_str).unwrap_or("");
    let line = group.get("line").and_then(Value::as_i64).unwrap_or(0);
    only.as_str() == Some(format!("{}:{line} in {}()", text("file"), text("function")).as_str())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_tree_node_keeps_what_its_path_does_not_say() {
        let mut value = json!({"truncated": true, "nodes": [
            {"path": ".", "name": "Main", "class": "Node", "text": "", "script": "res://main.gd"},
            {"path": "Ui/Start", "name": "Start", "class": "Button", "text": "START", "script": "", "visible": true},
            {"path": "Ui/Old", "name": "Old", "class": "Label", "text": "", "visible": false},
            {"path": "Player", "name": "Player", "class": "Node2D", "text": "", "position": [793.599975585938, 2.0], "visible": true},
        ]});
        tree(&mut value);
        assert_eq!(
            value["nodes"],
            json!([
                {"path": ".", "name": "Main", "class": "Node", "script": "res://main.gd"},
                {"path": "Ui/Start", "class": "Button", "text": "START"},
                {"path": "Ui/Old", "class": "Label", "visible": false},
                {"path": "Player", "class": "Node2D", "position": [793.6, 2.0]},
            ])
        );
        assert!(
            value["hint"]
                .as_str()
                .is_some_and(|hint| hint.contains("max_nodes"))
        );
    }

    #[test]
    fn only_a_tree_without_a_filter_or_a_limit_is_an_overview() {
        for (given, expected) in [
            (json!({}), json!(60)),
            (
                json!({"root": "Ui", "name": "", "max_nodes": null}),
                json!(60),
            ),
            (json!({"max_nodes": 300}), json!(300)),
            (json!({"text": "START"}), Value::Null),
        ] {
            let mut params = given;
            limit_tree(&mut params);
            assert_eq!(params["max_nodes"], expected, "{params}");
        }
    }

    fn kept() -> Value {
        json!({"error_count": 1, "warning_count": 5, "group_count": 4, "groups": [
            {"level": "warning", "text": "UNUSED_VARIABLE: x", "function": "GDScript::reload", "file": "res://a.gd", "line": 3, "count": 2, "stack": ["res://a.gd:3 in GDScript::reload()"]},
            {"level": "warning", "text": "UNUSED_VARIABLE: y", "function": "GDScript::reload", "file": "res://a.gd", "line": 9, "count": 1},
            {"level": "warning", "text": "TODO: mine", "function": "push_warning", "file": "res://a.gd", "line": 5, "count": 2, "stack": ["res://a.gd:5 in _ready()"]},
            {"level": "error", "text": "Broken", "function": "_ready", "file": "res://a.gd", "line": 7, "count": 1, "stack": ["res://a.gd:7 in _ready()"]},
        ]})
    }

    #[test]
    fn analyzer_warnings_are_counted_and_the_games_own_are_listed() {
        let mut all = kept();
        debugger_errors(&mut all, "all");
        let texts: Vec<&str> = all["groups"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|group| group["text"].as_str())
            .collect();
        assert_eq!(texts, ["TODO: mine", "Broken"], "{all}");
        assert_eq!(
            all["analyzer_warnings"]["by_code"],
            json!({"UNUSED_VARIABLE": 3})
        );
        assert_eq!(all["warning_count"], 5);
        // The error's stack repeats its place; the warning's names the caller.
        assert!(all["groups"][1].get("stack").is_none(), "{all}");
        assert!(all["groups"][0].get("stack").is_some(), "{all}");
    }

    #[test]
    fn level_warning_lists_every_one() {
        let mut listed = kept();
        debugger_errors(&mut listed, "warning");
        assert_eq!(listed["groups"].as_array().map(Vec::len), Some(4));
        assert!(listed.get("analyzer_warnings").is_none());
    }

    #[test]
    fn a_cut_list_sends_the_reader_to_the_errors() {
        let mut cut = kept();
        cut["omitted_groups"] = json!(50);
        debugger_errors(&mut cut, "all");
        let hint = cut["analyzer_warnings"]["hint"].as_str().unwrap_or("");
        assert!(hint.contains("level \"error\""), "{hint}");
    }
}
