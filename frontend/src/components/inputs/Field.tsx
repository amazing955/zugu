import type { ChangeEvent } from "react";
import { Icon } from "../common/Icon";

export function Field({
  label,
  placeholder,
  icon,
  value,
  onChange,
  type = "text",
  autoComplete,
  required = false,
  readOnly,
}: {
  label?: string;
  placeholder: string;
  icon?: string;
  value?: string;
  onChange?: (value: string) => void;
  type?: string;
  autoComplete?: string;
  required?: boolean;
  readOnly?: boolean;
}) {
  return (
    <label className="field-wrap">
      {label && <span className="field-label">{label}</span>}
      <div className="field">
        {icon && <Icon name={icon} size={18} />}
        <input
          type={type}
          placeholder={placeholder}
          value={value}
          onChange={(event: ChangeEvent<HTMLInputElement>) => onChange?.(event.target.value)}
          autoComplete={autoComplete}
          required={required}
          readOnly={readOnly ?? (value !== undefined && !onChange)}
        />
      </div>
    </label>
  );
}
