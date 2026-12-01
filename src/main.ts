import { invoke } from "@tauri-apps/api/core";
import "./styles.css";

type MetricViewModel = {
  id: string;
  label: string;
  usedPercentage: number | null;
  resetAt: string | null;
};

type ProviderViewModel = {
  id: string;
  name: string;
  status: string;
  metrics: MetricViewModel[];
};

type UsageViewModel = {
  providers: ProviderViewModel[];
  lastRefreshAt: string | null;
  refreshing: boolean;
  lastError: string | null;
};

function requiredElement<T extends Element>(selector: string): T {
  const element = document.querySelector<T>(selector);
  if (!element) {
    throw new Error(`Required application element is missing: ${selector}`);
  }
  return element;
}

const providersElement = requiredElement<HTMLElement>("#providers");
const statusElement = requiredElement<HTMLElement>("#status");
const lastRefreshElement = requiredElement<HTMLElement>("#last-refresh");
const refreshButton = requiredElement<HTMLButtonElement>("#refresh");

function renderMetric(metric: MetricViewModel): HTMLElement {
  const value = metric.usedPercentage === null ? "—" : `${metric.usedPercentage}%`;
  const progress = metric.usedPercentage === null ? 0 : metric.usedPercentage;
  const card = document.createElement("article");
  card.className = "metric";

  const heading = document.createElement("div");
  heading.className = "metric-heading";
  const label = document.createElement("span");
  label.textContent = metric.label;
  const valueElement = document.createElement("strong");
  valueElement.textContent = value;
  heading.append(label, valueElement);

  const progressElement = document.createElement("div");
  progressElement.className = "progress";
  progressElement.role = "progressbar";
  progressElement.ariaValueMin = "0";
  progressElement.ariaValueMax = "100";
  progressElement.ariaValueNow = String(progress);
  const progressBar = document.createElement("span");
  progressBar.style.width = `${progress}%`;
  progressElement.append(progressBar);
  card.append(heading, progressElement);

  if (metric.resetAt) {
    const reset = document.createElement("p");
    reset.className = "metric-reset";
    reset.textContent = `Resets ${new Date(metric.resetAt).toLocaleString()}`;
    card.append(reset);
  }
  return card;
}

function render(state: UsageViewModel): void {
  const cards = state.providers.map((provider) => {
    const card = document.createElement("section");
    card.className = "provider";
    card.dataset.provider = provider.id;

    const heading = document.createElement("div");
    heading.className = "provider-heading";
    const name = document.createElement("h2");
    name.textContent = provider.name;
    const status = document.createElement("span");
    status.className = "provider-status";
    status.textContent = provider.status;
    heading.append(name, status);

    card.append(heading, ...provider.metrics.map(renderMetric));
    return card;
  });
  providersElement.replaceChildren(...cards);

  statusElement.textContent = state.lastError ?? (state.refreshing ? "Refreshing…" : "Ready");
  statusElement.classList.toggle("error", state.lastError !== null);
  lastRefreshElement.textContent = state.lastRefreshAt
    ? `Last refresh: ${new Date(state.lastRefreshAt).toLocaleString()}`
    : "Not refreshed yet";
  refreshButton.disabled = state.refreshing;
}

async function loadState(): Promise<void> {
  try {
    render(await invoke<UsageViewModel>("get_state"));
  } catch (error) {
    statusElement.textContent = String(error);
    statusElement.classList.add("error");
  }
}

refreshButton.addEventListener("click", async () => {
  refreshButton.disabled = true;
  statusElement.textContent = "Refreshing…";
  try {
    render(await invoke<UsageViewModel>("refresh_now"));
  } catch (error) {
    statusElement.textContent = String(error);
    statusElement.classList.add("error");
  } finally {
    refreshButton.disabled = false;
  }
});

void loadState();
