const THEME_STORAGE_KEY = "pocketlm_theme_preference";
const DARK_MODE_QUERY = "(prefers-color-scheme: dark)";
const systemTheme = window.matchMedia(DARK_MODE_QUERY);
let themePreference = null;

try {
  const storedTheme = window.localStorage.getItem(THEME_STORAGE_KEY);
  if (storedTheme === "light" || storedTheme === "dark") {
    themePreference = storedTheme;
  }
} catch (error) {
  console.warn("PocketLM could not restore the theme preference.", error);
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.content = theme === "dark" ? "#151a16" : "#f6f7f5";

  const nextTheme = theme === "dark" ? "light" : "dark";
  const toggle = document.querySelector("#theme-toggle");
  if (toggle) {
    toggle.setAttribute("aria-label", `Switch to ${nextTheme} mode`);
    toggle.title = `Switch to ${nextTheme} mode`;
  }
}

function getSystemTheme() {
  return systemTheme.matches ? "dark" : "light";
}

applyTheme(themePreference || getSystemTheme());

document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.querySelector("#theme-toggle");
  if (!toggle) return;

  applyTheme(document.documentElement.dataset.theme);
  toggle.addEventListener("click", () => {
    themePreference = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(themePreference);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, themePreference);
    } catch (error) {
      console.warn("PocketLM could not save the theme preference.", error);
    }
  });

  systemTheme.addEventListener("change", (event) => {
    if (themePreference === null) applyTheme(event.matches ? "dark" : "light");
  });
});
