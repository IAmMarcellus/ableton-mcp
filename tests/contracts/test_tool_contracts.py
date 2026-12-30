from MCP_Server.server.tool_contracts import TOOL_CONTRACTS, tool_contract_catalog

LEGACY_CLIENT_TOOLS = {
    "session_control",
    "track_management",
    "track_creation",
    "browser_navigation",
    "browser_loading",
    "drum_rack_management",
    "clip_management",
    "notes_management",
    "arrangement_clip_management",
    "routing_management",
    "recording_control",
    "device_parameters",
    "device_effects",
    "eq_control",
    "clip_automation",
    "arrangement_automation",
    "automation_recording",
    "audio_capture",
}


def test_contract_catalog_covers_legacy_client_tools():
    names = {tool["name"] for tool in TOOL_CONTRACTS}

    assert LEGACY_CLIENT_TOOLS <= names
    assert tool_contract_catalog()["schema_version"] == 1


def test_browser_navigation_contract_matches_handler_actions():
    contract = next(tool for tool in TOOL_CONTRACTS if tool["name"] == "browser_navigation")
    actions = {action["name"] for action in contract["actions"]}

    assert actions == {
        "search_browser",
        "get_browser_folders",
        "get_tree",
        "get_items_at_path",
    }


def test_browser_loading_contract_matches_handler_actions():
    contract = next(tool for tool in TOOL_CONTRACTS if tool["name"] == "browser_loading")
    actions = {action["name"] for action in contract["actions"]}

    assert actions == {
        "load_instrument_or_effect",
        "load_drum_kit",
        "ensure_playable_instrument",
    }


def test_drum_rack_management_contract_actions():
    contract = next(tool for tool in TOOL_CONTRACTS if tool["name"] == "drum_rack_management")
    actions = {action["name"] for action in contract["actions"]}

    assert contract["required_top_level"] == ["action", "track_index"]
    assert actions == {"create", "update_pads", "inspect"}


def test_clip_management_contract_program_change_actions():
    contract = next(tool for tool in TOOL_CONTRACTS if tool["name"] == "clip_management")
    actions = {action["name"]: action for action in contract["actions"]}

    assert "get_program_change" in actions
    assert {"bank", "sub_bank", "program"} <= set(actions["set_program_change"]["optional_params"])
    assert actions["send_program_change"]["required_params"] == ["program"]


def test_device_parameters_contract_plugin_preset_actions():
    contract = next(tool for tool in TOOL_CONTRACTS if tool["name"] == "device_parameters")
    actions = {action["name"]: action for action in contract["actions"]}

    assert "get_plugin_presets" in actions
    assert actions["select_plugin_preset"]["required_any_params"] == [
        ["preset_index", "preset_name"]
    ]


def test_midi_program_change_contract_actions():
    contract = next(tool for tool in TOOL_CONTRACTS if tool["name"] == "midi_program_change")
    actions = {action["name"]: action for action in contract["actions"]}

    assert contract["required_top_level"] == ["action"]
    assert contract["optional_top_level"] == ["track_index", "params"]
    assert set(actions) == {"status", "ensure_bridge", "send"}
    assert actions["ensure_bridge"]["required_top_level"] == ["track_index"]
    assert actions["ensure_bridge"]["required_params"] == ["target_device_index"]
    assert actions["send"]["required_top_level"] == ["track_index"]
    assert actions["send"]["required_params"] == ["target_device_index", "program"]


def test_native_program_change_contract_actions():
    contract = next(tool for tool in TOOL_CONTRACTS if tool["name"] == "native_program_change")
    actions = {action["name"]: action for action in contract["actions"]}

    assert contract["required_top_level"] == ["action"]
    assert contract["optional_top_level"] == ["track_index", "params"]
    assert set(actions) == {"status", "send"}
    assert actions["status"]["required_top_level"] == ["track_index"]
    assert actions["send"]["required_top_level"] == ["track_index"]
    assert actions["send"]["required_params"] == ["program"]
    assert actions["send"]["param_enums"] == {"slot_policy": ["reserved_empty", "requested"]}


def test_action_contracts_have_machine_readable_keys():
    for tool in TOOL_CONTRACTS:
        assert "name" in tool
        assert "required_top_level" in tool
        assert "actions" in tool
        for action in tool["actions"]:
            assert "name" in action
            assert "required_top_level" in action
            assert "required_params" in action
            assert "required_any_params" in action
            assert "param_enums" in action
