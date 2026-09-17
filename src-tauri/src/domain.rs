use serde::Serialize;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum ProviderId {
    Codex,
    Claude,
    Copilot,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MetricViewModel {
    pub id: String,
    pub label: String,
    pub used_percentage: Option<u8>,
    pub reset_at: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ProviderViewModel {
    pub id: ProviderId,
    pub name: String,
    pub status: String,
    pub metrics: Vec<MetricViewModel>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct UsageViewModel {
    pub providers: Vec<ProviderViewModel>,
    pub last_refresh_at: Option<String>,
    pub refreshing: bool,
    pub last_error: Option<String>,
}

impl UsageViewModel {
    pub fn initial() -> Self {
        Self {
            providers: vec![
                placeholder_provider(ProviderId::Codex, "Codex", "Weekly"),
                placeholder_provider(ProviderId::Claude, "Claude", "Weekly"),
                placeholder_provider(ProviderId::Copilot, "GitHub Copilot", "Monthly"),
            ],
            last_refresh_at: None,
            refreshing: false,
            last_error: None,
        }
    }
}

fn placeholder_provider(id: ProviderId, name: &str, metric: &str) -> ProviderViewModel {
    ProviderViewModel {
        id,
        name: name.to_owned(),
        status: "Not connected".to_owned(),
        metrics: vec![MetricViewModel {
            id: metric.to_ascii_lowercase(),
            label: metric.to_owned(),
            used_percentage: None,
            reset_at: None,
        }],
    }
}

pub fn used_percentage(remaining_fraction: f64) -> u8 {
    ((1.0 - remaining_fraction).clamp(0.0, 1.0) * 100.0).round() as u8
}

#[cfg(test)]
mod tests {
    use super::{ProviderId, UsageViewModel, used_percentage};

    #[test]
    fn used_percentage_is_inverted_and_clamped() {
        assert_eq!(used_percentage(0.75), 25);
        assert_eq!(used_percentage(-1.0), 100);
        assert_eq!(used_percentage(2.0), 0);
    }

    #[test]
    fn initial_state_has_all_supported_providers() {
        let state = UsageViewModel::initial();
        let ids = state
            .providers
            .iter()
            .map(|provider| provider.id)
            .collect::<Vec<_>>();
        assert_eq!(
            ids,
            vec![ProviderId::Codex, ProviderId::Claude, ProviderId::Copilot]
        );
    }
}
