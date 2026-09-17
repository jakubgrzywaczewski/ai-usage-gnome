mod domain;

use std::sync::RwLock;

use chrono::Utc;
use domain::UsageViewModel;
use tauri::{
    AppHandle, Manager, State, WebviewUrl, WebviewWindowBuilder,
    menu::{Menu, MenuItem},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
};

struct ApplicationState {
    view: RwLock<UsageViewModel>,
}

impl Default for ApplicationState {
    fn default() -> Self {
        Self {
            view: RwLock::new(UsageViewModel::initial()),
        }
    }
}

#[tauri::command]
fn get_state(state: State<'_, ApplicationState>) -> Result<UsageViewModel, String> {
    state
        .view
        .read()
        .map(|view| view.clone())
        .map_err(|_| "Application state is unavailable".to_owned())
}

#[tauri::command]
fn refresh_now(state: State<'_, ApplicationState>) -> Result<UsageViewModel, String> {
    let mut view = state
        .view
        .write()
        .map_err(|_| "Application state is unavailable".to_owned())?;
    view.last_refresh_at = Some(Utc::now().to_rfc3339());
    view.last_error = None;
    Ok(view.clone())
}

fn show_main_window(app: &AppHandle) -> tauri::Result<()> {
    let window = match app.get_webview_window("main") {
        Some(window) => window,
        None => WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
            .title("AI Usage")
            .inner_size(520.0, 720.0)
            .min_inner_size(380.0, 480.0)
            .build()?,
    };
    window.show()?;
    window.set_focus()?;
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(ApplicationState::default())
        .invoke_handler(tauri::generate_handler![get_state, refresh_now])
        .setup(|app| {
            let open = MenuItem::with_id(app, "open", "Open AI Usage", true, None::<&str>)?;
            let refresh = MenuItem::with_id(app, "refresh", "Refresh", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &refresh, &quit])?;

            let mut tray = TrayIconBuilder::new()
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "open" => {
                        let _ = show_main_window(app);
                    }
                    "refresh" => {
                        let state = app.state::<ApplicationState>();
                        if let Ok(mut view) = state.view.write() {
                            view.last_refresh_at = Some(Utc::now().to_rfc3339());
                            view.last_error = None;
                        }
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        let _ = show_main_window(tray.app_handle());
                    }
                });

            if let Some(icon) = app.default_window_icon() {
                tray = tray.icon(icon.clone());
            }
            tray.build(app)?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("failed to run AI Usage");
}
