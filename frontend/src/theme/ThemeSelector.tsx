import { Monitor, Moon, Sun, type LucideIcon } from "lucide-react";
import { useTheme, type ThemeChoice } from "./ThemeContext";

const OPTIONS: { value: ThemeChoice; label: string; hint: string; icon: LucideIcon }[] = [
  { value: "light", label: "Light", hint: "Always use light colours", icon: Sun },
  { value: "dark", label: "Dark", hint: "Always use dark colours", icon: Moon },
  { value: "system", label: "System", hint: "Match your device setting", icon: Monitor },
];

/** Radio group: arrow keys move between options, as native radios do. */
export function ThemeSelector() {
  const { choice, resolved, setChoice } = useTheme();
  return (
    <fieldset className="theme-selector">
      <legend>Theme</legend>
      <div className="segmented">
        {OPTIONS.map((o) => (
          <label key={o.value} className={`segmented__option ${choice === o.value ? "is-selected" : ""}`}>
            <input
              type="radio"
              name="theme"
              value={o.value}
              checked={choice === o.value}
              onChange={() => setChoice(o.value)}
              aria-describedby={`theme-${o.value}-hint`}
            />
            <span className="segmented__label">
              <o.icon size={16} aria-hidden="true" />
              {o.label}
            </span>
          </label>
        ))}
      </div>
      {/* Descriptions live outside the labels so each option's name is just "Light"/"Dark"/"System". */}
      {OPTIONS.map((o) => (
        <span key={o.value} id={`theme-${o.value}-hint`} className="visually-hidden">
          {o.hint}
        </span>
      ))}
      <p className="field-hint" aria-live="polite">
        {choice === "system" ? `Following your device: currently ${resolved}.` : `Saved on this device: ${resolved}.`}
      </p>
    </fieldset>
  );
}
