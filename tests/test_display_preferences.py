from ai_usage.domain.models import DisplayPreferences, ProviderID


def test_provider_hidden_from_tray_and_panel_is_not_refreshed() -> None:
    prefs = DisplayPreferences(
        hidden_providers={ProviderID.COPILOT},
        hidden_panel_providers={ProviderID.COPILOT},
    )

    assert prefs.refreshed_providers == {ProviderID.CLAUDE, ProviderID.CODEX}


def test_provider_visible_in_panel_only_is_still_refreshed() -> None:
    prefs = DisplayPreferences(hidden_providers={ProviderID.COPILOT})

    assert ProviderID.COPILOT in prefs.refreshed_providers


def test_showing_a_hidden_provider_requests_an_immediate_refresh() -> None:
    hidden = DisplayPreferences(
        hidden_providers={ProviderID.COPILOT},
        hidden_panel_providers={ProviderID.COPILOT},
    )
    shown = DisplayPreferences(hidden_providers={ProviderID.COPILOT})

    assert shown.should_refresh_now(hidden)
    assert not hidden.should_refresh_now(shown)
    assert not shown.should_refresh_now(shown)
