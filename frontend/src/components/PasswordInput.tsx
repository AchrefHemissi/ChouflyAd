// A password field with an eye to show or hide what is typed (#86): log in, sign up, a new password, the settings.
import { useState, type ComponentProps, type ElementType } from "react";
import { t } from "../lib/i18n";

/** `as`: the field to draw (the settings use their own Input). */
export function PasswordInput({ as: Field = "input", className = "", ...props }: Omit<ComponentProps<"input">, "type"> & { as?: ElementType }) {
  const [shown, setShown] = useState(false);
  const label = t(shown ? "pw_hide" : "pw_show");
  return (
    <span className="pw" dir="ltr">
      <Field {...props} className={`pw-in ${className}`} type={shown ? "text" : "password"} dir="ltr" autoCapitalize="off" spellCheck={false} />
      <button type="button" className="pw-eye" aria-label={label} title={label}
        onMouseDown={(e) => e.preventDefault()} onClick={() => setShown(!shown)}>
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="3" />{shown ? <path d="M4 20 20 4" /> : null}</svg>
      </button>
    </span>
  );
}
